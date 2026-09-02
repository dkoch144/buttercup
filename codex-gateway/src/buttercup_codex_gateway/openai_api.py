"""OpenAI Chat Completions compatibility endpoint backed by Codex."""

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from .codex import CodexResult, CodexRunner, CodexUnavailableError
from .conversations import ConversationStore
from .settings import Settings


class ChatCompletionRequest(BaseModel):
    model: str = "codex"
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] | None = None
    tool_choice: Any = None
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool = False


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(item.get("text", "")) for item in content if isinstance(item, dict))
    return str(content)


def _tool_schema(tools: list[dict[str, Any]] | None) -> str:
    if not tools:
        return "Return JSON exactly matching: {\"kind\": \"message\", \"content\": string}."
    functions = [tool.get("function", tool) for tool in tools]
    return (
        "Choose the next action. Return JSON exactly matching one of: "
        "{\"kind\": \"message\", \"content\": string} or "
        "{\"kind\": \"tool_calls\", \"calls\": [{\"name\": string, \"arguments\": object}]}. "
        "Only call a function from this JSON Schema list: "
        + json.dumps(functions)
    )


def _response_schema(tools: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Codex output schema; tool names/arguments are additionally checked by callers."""
    message = {
        "type": "object",
        "properties": {"kind": {"type": "string", "const": "message"}, "content": {"type": "string"}},
        "required": ["kind", "content"],
        "additionalProperties": False,
    }
    if not tools:
        return message
    return {
        "anyOf": [
            message,
            {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "const": "tool_calls"},
                    "calls": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}, "arguments": {"type": "object"}},
                            "required": ["name", "arguments"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["kind", "calls"],
                "additionalProperties": False,
            },
        ]
    }


def _prompt(request: ChatCompletionRequest) -> str:
    transcript = "\n\n".join(
        f"<{message.get('role', 'user')}>\n{_message_text(message)}\n</{message.get('role', 'user')}>"
        for message in request.messages
    )
    return (
        "You are the model behind an OpenAI-compatible API. Do not use shell, files, network, or Codex tools. "
        "Use only the supplied conversation and choose the next assistant response.\n\n"
        f"CONVERSATION:\n{transcript}\n\n{_tool_schema(request.tools)}"
    )


def _decode_result(text: str) -> dict[str, Any]:
    try:
        start, end = text.find("{"), text.rfind("}")
        decoded = json.loads(text[start : end + 1])
        if decoded.get("kind") == "message" and isinstance(decoded.get("content"), str):
            return decoded
        if decoded.get("kind") == "tool_calls" and isinstance(decoded.get("calls"), list):
            return decoded
    except (json.JSONDecodeError, TypeError):
        pass
    return {"kind": "message", "content": text}


def _completion(request: ChatCompletionRequest, result: CodexResult) -> dict[str, Any]:
    parsed = _decode_result(result.text)
    message: dict[str, Any] = {"role": "assistant", "content": parsed.get("content", "")}
    finish_reason = "stop"
    if parsed["kind"] == "tool_calls":
        message["content"] = None
        message["tool_calls"] = [
            {
                "id": f"call_{uuid.uuid4().hex}",
                "type": "function",
                "function": {"name": call["name"], "arguments": json.dumps(call.get("arguments", {}))},
            }
            for call in parsed["calls"]
            if isinstance(call, dict) and isinstance(call.get("name"), str)
        ]
        finish_reason = "tool_calls"
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": request.model,
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def create_app(settings: Settings, runner: CodexRunner | None = None) -> FastAPI:
    app = FastAPI(title="Buttercup Codex Gateway")
    app.state.settings = settings
    app.state.runner = runner or CodexRunner(settings.model, str(settings.workspace))
    app.state.conversations = ConversationStore(settings.database_path)

    async def authenticate(authorization: str | None = Header(default=None)) -> None:
        if authorization != f"Bearer {settings.token}":
            raise HTTPException(status_code=401, detail="Invalid Codex gateway token")

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz() -> dict[str, str]:
        return {"status": "ready"}

    @app.post("/v1/chat/completions", dependencies=[Depends(authenticate)])
    async def chat_completions(
        payload: ChatCompletionRequest,
        x_application_id: str | None = Header(default=None),
        x_conversation_id: str | None = Header(default=None),
        x_codex_gateway_mode: str = Header(default="stateless"),
    ):
        if not payload.messages:
            raise HTTPException(status_code=400, detail="messages must not be empty")
        use_conversation = x_codex_gateway_mode == "conversation"
        if use_conversation and (not x_application_id or not x_conversation_id):
            raise HTTPException(status_code=400, detail="conversation mode requires application and conversation IDs")
        thread_id = None
        if use_conversation:
            thread_id = app.state.conversations.get(x_application_id, x_conversation_id)
        try:
            result = await app.state.runner.run(_prompt(payload), thread_id, _response_schema(payload.tools))
        except CodexUnavailableError as error:
            raise HTTPException(status_code=503, detail=f"Codex is unavailable: {error}") from error
        if use_conversation and result.thread_id:
            app.state.conversations.put(x_application_id, x_conversation_id, result.thread_id)
        completion = _completion(payload, result)
        if not payload.stream:
            return JSONResponse(completion)

        async def stream() -> AsyncIterator[str]:
            choice = completion["choices"][0]
            delta: dict[str, Any] = {"role": "assistant"}
            if choice["message"].get("content"):
                delta["content"] = choice["message"]["content"]
            if choice["message"].get("tool_calls"):
                delta["tool_calls"] = choice["message"]["tool_calls"]
            chunk = {**completion, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}
            yield f"data: {json.dumps(chunk)}\n\n"
            yield f"data: {json.dumps({**completion, 'object': 'chat.completion.chunk', 'choices': [{'index': 0, 'delta': {}, 'finish_reason': choice['finish_reason']}]})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app
