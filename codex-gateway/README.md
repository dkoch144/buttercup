# Buttercup Codex Gateway

This local service translates OpenAI Chat Completions requests into Codex turns that use the host's browser-authenticated Codex session. `CODEX_GATEWAY_TOKEN` protects the local bridge; it is not an OpenAI API key.

## Run locally

Create a random bridge token in your password manager. Use the same token in the gateway and client terminals.

```bash
cd codex-gateway
uv sync --locked
codex login --device-auth
read -rsp 'Gateway bridge token: ' CODEX_GATEWAY_TOKEN
printf '\n'
export CODEX_GATEWAY_TOKEN
uv run --locked buttercup-codex-gateway
```

The process listens on `127.0.0.1:8080` and uses `/tmp/buttercup-codex-gateway-workspace` by default. Override the
working directory with `CODEX_GATEWAY_WORKSPACE` when necessary. For Minikube, bind to a private interface with
`CODEX_GATEWAY_HOST`. See the [setup guide](SETUP.md) for the network check.

## Manual client

In a second terminal:

```bash
cd codex-gateway
read -rsp 'Same gateway bridge token: ' CODEX_GATEWAY_TOKEN
printf '\n'
export CODEX_GATEWAY_TOKEN
CODEX_GATEWAY_URL=http://127.0.0.1:8080/v1 uv run --locked python examples/manual_chat.py
```

The gateway supports stateless OpenAI-compatible requests and explicit conversations using `X-Application-ID`, `X-Conversation-ID`, and `X-Codex-Gateway-Mode: conversation`.
