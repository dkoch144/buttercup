import json
from pathlib import Path

import httpx
import pytest

from buttercup_codex_gateway.codex import CodexResult
from buttercup_codex_gateway.openai_api import _response_schema, create_app
from buttercup_codex_gateway.settings import Settings

WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
    },
}


class FakeRunner:
    def __init__(self, text: str) -> None:
        self.text = text
        self.thread_ids: list[str | None] = []
        self.prompt = ""

    async def run(self, prompt: str, thread_id: str | None = None, output_schema: dict | None = None) -> CodexResult:
        self.thread_ids.append(thread_id)
        self.prompt = prompt
        return CodexResult(self.text, "thread-1")


def app(tmp_path: Path, runner: FakeRunner):
    return create_app(Settings("test-token", tmp_path / "state.sqlite", tmp_path, "codex"), runner)


def test_tool_output_schema_uses_closed_objects_and_string_arguments() -> None:
    schema = _response_schema([WEATHER_TOOL])
    assert schema["type"] == "object"
    assert "anyOf" not in schema
    assert schema["properties"]["kind"] == {"type": "string", "enum": ["message", "tool_calls"]}
    call_schema = schema["properties"]["calls"]["items"]
    assert call_schema["properties"]["arguments"] == {"type": "string"}
    for object_schema in (schema, call_schema):
        assert object_schema["additionalProperties"] is False
        assert set(object_schema["required"]) == set(object_schema["properties"])


@pytest.mark.asyncio
async def test_text_completion(tmp_path: Path) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app(tmp_path, FakeRunner('{"kind":"message","content":"hello"}'))),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer test-token"},
            json={"messages": [{"role": "user", "content": "hi"}]},
        )
    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == "hello"


@pytest.mark.asyncio
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("tool", [WEATHER_TOOL, WEATHER_TOOL["function"]])
async def test_tool_call_completion(tmp_path: Path, stream: bool, tool: dict) -> None:
    arguments = json.dumps({"city": "Paris"})
    runner = FakeRunner(
        json.dumps(
            {
                "kind": "tool_calls",
                "content": "",
                "calls": [{"name": "get_weather", "arguments": arguments}],
            }
        )
    )
    headers = {"Authorization": "Bearer test-token"}
    messages = [{"role": "user", "content": "What is the weather in Paris?"}]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app(tmp_path, runner)),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/v1/chat/completions",
            headers=headers,
            json={"messages": messages, "tools": [tool], "stream": stream},
        )
        assert response.status_code == 200
        if stream:
            delta, stop, done = [line.removeprefix("data: ") for line in response.text.splitlines() if line]
            message = json.loads(delta)["choices"][0]["delta"]
            assert message["tool_calls"][0].pop("index") == 0
            assert json.loads(stop)["choices"][0]["finish_reason"] == "tool_calls"
            assert done == "[DONE]"
        else:
            choice = response.json()["choices"][0]
            assert choice["finish_reason"] == "tool_calls"
            message = choice["message"]
            assert message["content"] is None
        call = message["tool_calls"][0]
        assert call["type"] == "function"
        assert call["function"] == {"name": "get_weather", "arguments": arguments}

        result = {"role": "tool", "tool_call_id": call["id"], "content": "Sunny"}
        runner.text = '{"kind":"message","content":"It is sunny in Paris.","calls":[]}'
        follow_up = await client.post(
            "/v1/chat/completions",
            headers=headers,
            json={"messages": [*messages, message, result], "tools": [tool]},
        )
    assert follow_up.status_code == 200
    assert follow_up.json()["choices"][0]["message"]["content"] == "It is sunny in Paris."
    assert f'"tool_calls": {json.dumps([call])}' in runner.prompt
    assert f'"tool_call_id": "{call["id"]}", "content": "Sunny"' in runner.prompt


@pytest.mark.asyncio
async def test_invalid_tool_arguments_return_bad_gateway(tmp_path: Path) -> None:
    runner = FakeRunner('{"kind":"tool_calls","content":"","calls":[{"name":"get_weather","arguments":"[]"}]}')
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app(tmp_path, runner)), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer test-token"},
            json={"messages": [{"role": "user", "content": "What is the weather?"}], "tools": [WEATHER_TOOL]},
        )
    assert response.status_code == 502


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_tool", [{"function": None}, {"function": {}}, {"name": []}])
async def test_malformed_tool_is_rejected_before_running_codex(tmp_path: Path, bad_tool: dict) -> None:
    runner = FakeRunner('{"kind":"message","content":"ok"}')
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app(tmp_path, runner)), base_url="http://test"
    ) as client:
        response = await client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer test-token"},
            json={"messages": [{"role": "user", "content": "Hello"}], "tools": [WEATHER_TOOL, bad_tool]},
        )
    assert response.status_code == 422
    assert runner.thread_ids == []


@pytest.mark.asyncio
async def test_conversations_are_resumed(tmp_path: Path) -> None:
    runner = FakeRunner('{"kind":"message","content":"ok"}')
    headers = {
        "Authorization": "Bearer test-token",
        "X-Application-ID": "one",
        "X-Conversation-ID": "same",
        "X-Codex-Gateway-Mode": "conversation",
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app(tmp_path, runner)), base_url="http://test"
    ) as client:
        await client.post(
            "/v1/chat/completions", headers=headers, json={"messages": [{"role": "user", "content": "one"}]}
        )
        await client.post(
            "/v1/chat/completions", headers=headers, json={"messages": [{"role": "user", "content": "two"}]}
        )
    assert runner.thread_ids == [None, "thread-1"]
