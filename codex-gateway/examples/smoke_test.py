"""Check text and function-call responses with a harmless arithmetic tool."""

import json
import os

import requests


def main() -> None:
    base_url = os.environ.get("CODEX_GATEWAY_URL", "http://127.0.0.1:8080/v1").rstrip("/")
    if not base_url.endswith("/v1"):
        base_url += "/v1"

    with requests.Session() as client:
        client.headers["Authorization"] = f"Bearer {os.environ['CODEX_GATEWAY_TOKEN']}"

        def complete(messages: list[dict], **options: object) -> dict:
            response = client.post(
                f"{base_url}/chat/completions",
                json={"model": "codex", "messages": messages, **options},
                timeout=45,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]

        marker = "gateway smoke ok"
        text = complete([{"role": "user", "content": f"Reply with exactly: {marker}"}])
        if text.get("content", "").strip() != marker:
            raise SystemExit("The text response did not match the smoke-test marker")
        print("Text completion passed")

        add = {
            "type": "function",
            "function": {
                "name": "add",
                "description": "Add two integers",
                "parameters": {
                    "type": "object",
                    "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                    "required": ["a", "b"],
                    "additionalProperties": False,
                },
            },
        }
        messages = [{"role": "user", "content": "Call add with a=2 and b=3, then reply with only the tool result."}]
        assistant = complete(messages, tools=[add])
        calls = assistant.get("tool_calls", [])
        if len(calls) != 1 or calls[0]["function"]["name"] != "add":
            raise SystemExit("Expected exactly one add tool call")
        call = calls[0]
        arguments = json.loads(call["function"]["arguments"])
        if arguments != {"a": 2, "b": 3}:
            raise SystemExit("The add tool call did not contain the expected arguments")
        result = {"role": "tool", "tool_call_id": call["id"], "content": str(arguments["a"] + arguments["b"])}
        answer = complete([*messages, assistant, result], tools=[add])
        if answer.get("content") != "5":
            raise SystemExit("The final response did not match the tool result")
        print("Tool round trip passed")


if __name__ == "__main__":
    main()
