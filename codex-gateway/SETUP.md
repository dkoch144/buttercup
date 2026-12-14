# Setting up the Buttercup Codex Gateway

This guide runs Buttercup without an OpenAI API key by routing requests to a local, browser-authenticated Codex session.

The gateway is for a single trusted workstation and binds to loopback by default.

## Prerequisites

- Python 3.12 and [`uv`](https://docs.astral.sh/uv/)
- Codex CLI installed and usable as `codex`
- A ChatGPT subscription with Codex access
- For a local Buttercup deployment: Docker, Minikube, and `kubectl`. The Minikube Docker driver must be able to reach the gateway on the host.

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

### Install Minikube for a local Buttercup deployment

For a fresh installation, decide on the gateway URL and create a random bridge token in your password manager **before** running the setup helper. Choose the URL for your Docker backend:

| Backend | Gateway URL |
| --- | --- |
| Docker Engine inside Linux or WSL 2 | `http://host.minikube.internal:8080/v1` |
| Docker Desktop | `http://host.docker.internal:8080/v1` |

The setup helper installs or verifies the local tools and generates deployment credentials in a private `deployment/env`. Enter both the URL and token at its Codex gateway prompts if you're leaving provider API keys empty. From the repository root, run:

```bash
./scripts/setup-local.sh
```

For an existing installation, edit `deployment/env` in place. For a host-only gateway test, skip the Buttercup setup and go to [Install and authenticate Codex](#1-install-and-authenticate-codex).

Alternatively, on x86-64 Linux, install Minikube directly and use the Docker driver. Docker must already be installed and usable by your non-root user:

```bash
curl -LO https://github.com/kubernetes/minikube/releases/latest/download/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
rm minikube-linux-amd64
minikube config set driver docker
minikube version
```

For macOS, Windows, ARM systems, or another driver, follow the [official Minikube installation guide](https://minikube.sigs.k8s.io/docs/start/). The private listener check below requires a running Minikube profile. Use the local `minikube` profile Buttercup selects for the deployment.

### Docker Desktop with the WSL 2 backend

When Docker Desktop uses the WSL 2 backend, configure CPU and memory limits in the Windows user's `%UserProfile%\.wslconfig` file, not in Docker Desktop's Resources panel. For a local Buttercup deployment, the following gives Minikube enough capacity for the merger workload:

```ini
[wsl2]
processors=10
memory=12GB
swap=4GB
```

From Windows PowerShell, apply the change with:

```powershell
wsl --shutdown
```

This stops every WSL distribution, including the tmux gateway session. Reopen your WSL terminal, restart Docker Desktop if it did not restart automatically, and start the gateway again. Set matching Minikube settings in `deployment/env` before recreating the local cluster:

```bash
export MINIKUBE_CPU=10
export MINIKUBE_MEMORY_GB=12
```

These settings apply when Buttercup starts Minikube. An already-running profile retains its existing resource limits.

## 1. Install and authenticate Codex

Install the gateway dependencies:

```bash
cd /path/to/buttercup/codex-gateway
uv sync --locked
```

Log in once using the browser/device flow:

```bash
codex login --device-auth
```

Complete the displayed browser flow. Codex stores this authenticated session locally; do not copy its session files into a container or commit them to the repository.

## 2. Start the gateway in tmux

Use the same bridge token you entered during setup. For a host-only test, create a random token in your password manager. Start the service:

```bash
tmux new -s buttercup-codex-gateway
cd /path/to/buttercup/codex-gateway
read -rsp 'Gateway bridge token: ' CODEX_GATEWAY_TOKEN
printf '\n'
export CODEX_GATEWAY_TOKEN
uv run --locked buttercup-codex-gateway
```

The gateway listens on `127.0.0.1:8080` by default and uses `/tmp/buttercup-codex-gateway-workspace` as its working directory. Detach from tmux with `Ctrl-b d`; reattach with:

```bash
tmux attach -t buttercup-codex-gateway
```

Stop it by attaching to the session and pressing `Ctrl-c`, or run `tmux kill-session -t buttercup-codex-gateway`.

## 3. Verify it manually

In another terminal, use the sample terminal client:

```bash
cd /path/to/buttercup/codex-gateway
read -rsp 'Same gateway bridge token: ' CODEX_GATEWAY_TOKEN
printf '\n'
export CODEX_GATEWAY_TOKEN
CODEX_GATEWAY_URL=http://127.0.0.1:8080/v1 uv run --locked python examples/manual_chat.py
```

Enter a prompt. The client uses a persistent conversation ID until `/new` or `/quit`.

For a health check:

```bash
curl http://127.0.0.1:8080/healthz
```

## 4. Configure Buttercup

Confirm that `deployment/env` contains the selected gateway URL and matching token. Update the file in place and keep its mode at `0600`.

For native Docker Engine, first check that the `minikube` profile is running with `minikube -p minikube status`. If it hasn't started, bring up that profile with the Docker driver and the CPU and memory allocations from `deployment/env`. Once it is running, look up `host.minikube.internal` from the node and compare the result with your WSL or Linux host's interface addresses:

```bash
minikube -p minikube ssh -- 'getent ahostsv4 host.minikube.internal'
ip -brief address
```

Set `CODEX_GATEWAY_HOST` to the matching private interface IP in `deployment/env`. Stop the loopback gateway if it is running, then restart it from the repository root so it reads both the host and the bridge token:

```bash
(
  source deployment/env
  cd codex-gateway
  uv run --locked buttercup-codex-gateway
)
```

Keep `CODEX_GATEWAY_URL` set to the Minikube-facing hostname with `/v1`. Restrict access to TCP port 8080 on the private interface to the Minikube network.

On Docker Desktop, the suggested URL is `http://host.docker.internal:8080/v1`. Use it after confirming that the alias reaches the gateway on the private interface you selected. If the alias does not route to an address available to the gateway process, verify the network path before configuring Buttercup.

From Minikube, use the same hostname to check `/healthz` on port 8080. When binding to a private IP, use that IP in place of loopback for host-side health checks and manual requests. Keep external provider keys empty for a Codex-only configuration.

## 5. Validate the gateway and Buttercup

Follow [VALIDATION.md](VALIDATION.md) for the staged health, pod, and end-to-end LLM checks.

## Operational notes

- The gateway uses a read-only Codex sandbox and asks Codex to return either assistant text or structured function calls. Buttercup continues to execute its own LangChain tools after receiving those calls.
- Gateway conversations are isolated by `X-Application-ID` and `X-Conversation-ID`. Standard OpenAI-compatible requests use the supplied `messages` as their complete, stateless context.
- If a gateway call returns HTTP 503, check that the tmux service is running and refresh the host authentication with `codex login --device-auth`.
- The gateway reports synthetic token usage because ChatGPT/Codex subscription usage is not API token billing. LiteLLM's normal provider-cost budget is therefore not a subscription quota meter.
