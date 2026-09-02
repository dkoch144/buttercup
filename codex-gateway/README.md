# Buttercup Codex Gateway

This local service translates OpenAI Chat Completions requests into Codex turns that use the host's browser-authenticated Codex session. `CODEX_GATEWAY_TOKEN` protects the local bridge; it is not an OpenAI API key.

## Run locally

```bash
cd codex-gateway
uv sync --extra dev
codex login --device-auth
export CODEX_GATEWAY_TOKEN="$(openssl rand -hex 32)"
echo $CODEX_GATEWAY_TOKEN
tmux new -s buttercup-codex-gateway
export CODEX_GATEWAY_TOKEN=<value produced above from echo>
uv run buttercup-codex-gateway
```

The process listens on port 8080 and uses `/tmp/buttercup-codex-gateway-workspace` by default. Override this empty
working directory with `CODEX_GATEWAY_WORKSPACE` when necessary. The Codex turn sandbox is read-only; this gateway is
for a single trusted workstation and must remain private to the host bridge—do not expose it to the Internet.

## Manual client

In a second terminal:

```bash
cd codex-gateway
export CODEX_GATEWAY_TOKEN=<the same token>
uv run python examples/manual_chat.py
```

The gateway supports stateless OpenAI-compatible requests and explicit conversations using `X-Application-ID`, `X-Conversation-ID`, and `X-Codex-Gateway-Mode: conversation`.
