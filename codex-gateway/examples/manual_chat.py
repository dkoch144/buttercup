"""A tiny manual client for the local Codex gateway."""

import os
import uuid

import requests

url = os.environ.get("CODEX_GATEWAY_URL", "http://127.0.0.1:8080/v1").rstrip("/")
token = os.environ["CODEX_GATEWAY_TOKEN"]
conversation_id = str(uuid.uuid4())

print("Type /new for a fresh conversation or /quit to exit.")
while True:
    prompt = input("You: ").strip()
    if prompt in {"/quit", "/exit"}:
        break
    if prompt == "/new":
        conversation_id = str(uuid.uuid4())
        print("Started a new conversation.")
        continue
    if not prompt:
        continue
    response = requests.post(
        f"{url}/chat/completions",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Application-ID": "manual-chat",
            "X-Conversation-ID": conversation_id,
            "X-Codex-Gateway-Mode": "conversation",
        },
        json={"model": "codex", "messages": [{"role": "user", "content": prompt}]},
        timeout=600,
    )
    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        print(f"Gateway request failed ({response.status_code}): {detail}")
        continue
    print("Codex:", response.json()["choices"][0]["message"]["content"])
