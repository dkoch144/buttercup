# Setting up the Buttercup Codex Gateway

This guide runs Buttercup without an OpenAI API key by routing requests to a local, browser-authenticated Codex session.

The gateway is for a single trusted workstation. Keep it on your private local network; do not expose it to the Internet.

## Prerequisites

- Python 3.12 and [`uv`](https://docs.astral.sh/uv/)
- Codex CLI installed and usable as `codex`
- A ChatGPT subscription with Codex access
- For a local Buttercup deployment: Docker/Minikube able to reach the host at `host.minikube.internal`

### Install uv

`uv` creates the isolated Python environment for the gateway, installs its dependencies, and runs its commands from that environment.

On macOS or Linux, install it with:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Close and reopen the terminal, then confirm that it is available:

```bash
uv --version
```

If the command is still not found, add the installer's bin directory to your shell `PATH` as instructed by the installer, then reopen the terminal again.

## 1. Install and authenticate Codex

Install the gateway dependencies:

```bash
cd /path/to/buttercup/codex-gateway
uv sync --extra dev
```

Log in once using the browser/device flow:

```bash
codex login --device-auth
```

Complete the displayed browser flow. Codex stores this authenticated session locally; do not copy its session files into a container or commit them to the repository.

## 2. Start the gateway in tmux

Generate a local bridge token. This token protects the gateway from other local clients; it is not an OpenAI API key.

```bash
export CODEX_GATEWAY_TOKEN="$(openssl rand -hex 32)"
```

Persist it in a local, untracked shell configuration or password manager before opening a new terminal. Then start the service:

```bash
tmux new -s buttercup-codex-gateway
cd /path/to/buttercup/codex-gateway
export CODEX_GATEWAY_TOKEN="<the generated token>"
uv run buttercup-codex-gateway
```

The gateway listens on port `8080` and uses `/tmp/buttercup-codex-gateway-workspace` as its working directory. Detach from tmux with `Ctrl-b d`; reattach with:

```bash
tmux attach -t buttercup-codex-gateway
```

Stop it by attaching to the session and pressing `Ctrl-c`, or run `tmux kill-session -t buttercup-codex-gateway`.

## 3. Verify it manually

In another terminal, use the sample terminal client:

```bash
cd /path/to/buttercup/codex-gateway
export CODEX_GATEWAY_TOKEN="<the generated token>"
uv run python examples/manual_chat.py
```

Enter a prompt. The client uses a persistent conversation ID until `/new` or `/quit`.

For a health check:

```bash
curl http://127.0.0.1:8080/healthz
```

## 4. Configure Buttercup

For a Minikube deployment, add these values to `deployment/env`:

```bash
export CODEX_GATEWAY_URL="http://host.minikube.internal:8080/v1"
export CODEX_GATEWAY_TOKEN="<the generated token>"
```

Leave `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and `GEMINI_API_KEY` empty. When `CODEX_GATEWAY_URL` is set, Buttercup's LLM factory sends its existing OpenAI-compatible requests directly to the gateway.

Run the normal deployment flow from the repository root:

```bash
./scripts/setup-local.sh
cd deployment
make up
```

The local setup script accepts the Codex gateway URL and bridge token as an alternative to third-party provider keys.

## 5. Validate the gateway and Buttercup

Follow [VALIDATION.md](VALIDATION.md) for the staged health, pod, and end-to-end LLM checks.

## Operational notes

- The gateway uses a read-only Codex sandbox and asks Codex to return either assistant text or structured function calls. Buttercup continues to execute its own LangChain tools after receiving those calls.
- Gateway conversations are isolated by `X-Application-ID` and `X-Conversation-ID`. Standard OpenAI-compatible requests use the supplied `messages` as their complete, stateless context.
- If a gateway call returns HTTP 503, check that the tmux service is running and refresh the host authentication with `codex login --device-auth`.
- The gateway reports synthetic token usage because ChatGPT/Codex subscription usage is not API token billing. LiteLLM's normal provider-cost budget is therefore not a subscription quota meter.
