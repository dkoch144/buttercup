from pathlib import Path

import pytest
import httpx
import pytest

from buttercup_codex_gateway.codex import CodexResult
from buttercup_codex_gateway.openai_api import _response_schema, create_app
from buttercup_codex_gateway.settings import Settings


class FakeRunner:
    def __init__(self, text: str) -> None:
        self.text = text
        self.thread_ids: list[str | None] = []

    async def run(self, prompt: str, thread_id: str | None = None, output_schema: dict | None = None) -> CodexResult:
        self.thread_ids.append(thread_id)
        return CodexResult(self.text, "thread-1")


def app(tmp_path: Path, runner: FakeRunner):
    return create_app(Settings("test-token", tmp_path / "state.sqlite", tmp_path, "codex"), runner)


def test_structured_output_schema_has_typed_constants() -> None:
    schema = _response_schema([{"type": "function", "function": {"name": "cat"}}])
    assert schema["anyOf"][0]["properties"]["kind"] == {"type": "string", "const": "message"}
    assert schema["anyOf"][1]["properties"]["kind"] == {"type": "string", "const": "tool_calls"}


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
async def test_tool_call_completion(tmp_path: Path) -> None:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(
            app=app(tmp_path, FakeRunner('{"kind":"tool_calls","calls":[{"name":"cat","arguments":{"path":"a.c"}}]}'))
        ),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer test-token"},
            json={"messages": [{"role": "user", "content": "inspect"}], "tools": [{"type": "function", "function": {"name": "cat"}}]},
        )
    assert response.json()["choices"][0]["finish_reason"] == "tool_calls"
    assert response.json()["choices"][0]["message"]["tool_calls"][0]["function"]["name"] == "cat"


@pytest.mark.asyncio
async def test_conversations_are_resumed(tmp_path: Path) -> None:
    runner = FakeRunner('{"kind":"message","content":"ok"}')
    headers = {
        "Authorization": "Bearer test-token",
        "X-Application-ID": "one",
        "X-Conversation-ID": "same",
        "X-Codex-Gateway-Mode": "conversation",
    }
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(tmp_path, runner)), base_url="http://test") as client:
        await client.post("/v1/chat/completions", headers=headers, json={"messages": [{"role": "user", "content": "one"}]})
        await client.post("/v1/chat/completions", headers=headers, json={"messages": [{"role": "user", "content": "two"}]})
    assert runner.thread_ids == [None, "thread-1"]
