# Validating Buttercup with the Codex Gateway

Validate the system in order. Each step proves one boundary before you depend on it in a Buttercup workload.

## 1. Verify the local gateway

The tmux gateway session must be running. Check its health endpoint:

```bash
curl http://127.0.0.1:8080/healthz
```

Expected output:

```json
{"status":"ok"}
```

Then make a real Codex request:

```bash
cd /path/to/buttercup/codex-gateway
export CODEX_GATEWAY_TOKEN="<your bridge token>"
uv run python examples/manual_chat.py
```

Enter a short prompt such as `Reply with exactly: gateway works`. A successful response proves the locally authenticated Codex session and the gateway's structured-output configuration are working.

If this returns HTTP 503, inspect the gateway's tmux output. Re-authenticate with `codex login --device-auth` when the error reports an unavailable or expired Codex session.

## 2. Deploy Buttercup with gateway configuration

Set the local deployment environment values:

```bash
export CODEX_GATEWAY_URL="http://host.minikube.internal:8080/v1"
export CODEX_GATEWAY_TOKEN="<your bridge token>"
```

For the generated `deployment/env` file, leave the external provider keys empty. Start the normal deployment:

```bash
cd /path/to/buttercup/deployment
make up
```

Wait for core services, patcher, and seed generator pods:

```bash
kubectl get pods -n crs
```

The relevant pods should report `Running`. Use the repository diagnostic script when pods are pending or restarting:

```bash
./diagnose.sh
```

## 3. Confirm a Buttercup pod received gateway configuration

Find a patcher pod and inspect only the gateway URL, never the token value:

```bash
kubectl get pods -n crs
kubectl exec -n crs <patcher-pod-name> -- env | grep '^CODEX_GATEWAY_URL='
```

Expected output is the configured `host.minikube.internal` URL. If it is absent, recreate the deployment after confirming the values generated from `deployment/env` contain both Codex gateway settings.

## 4. Execute one LLM request from Buttercup

Run a direct call through Buttercup's shared LLM factory in the patcher pod:

```bash
kubectl exec -it -n crs <patcher-pod-name> -- python -c '
from buttercup.common.llm import create_default_llm
print(create_default_llm().invoke("Reply with exactly: buttercup gateway works").content)
'
```

Expected output:

```text
buttercup gateway works
```

At the same time, the tmux gateway session should log a completion request. This proves the request originated in Buttercup and did not use an external provider credential.

## 5. Validate workloads

Inspect the patcher and seed-generator logs while submitting a normal challenge task through your usual CRS workflow:

```bash
kubectl logs -n crs <patcher-pod-name> --tail=100
kubectl logs -n crs <seed-gen-pod-name> --tail=100
```

Success means both components process work without `OPENAI_API_KEY`, Anthropic, Gemini, LiteLLM upstream, gateway-authentication, or structured-tool-call errors. The gateway tmux output should show requests from both workloads.

## Failure guide

| Symptom | Check |
| --- | --- |
| Gateway manual request returns 503 | Inspect the tmux log and rerun `codex login --device-auth` if authentication expired. |
| Pod cannot reach the gateway | Confirm the host bridge URL is `host.minikube.internal:8080`, the gateway is running, and its bridge token matches. |
| `CODEX_GATEWAY_URL` is absent in a pod | Recheck `deployment/env`, regenerate deployment values, then redeploy. |
| Pod is Pending or restarting | Run `deployment/diagnose.sh` and inspect its pod events and logs. |
| Tool-call response fails in seed generation | Capture the gateway error body and the seed-generator log around the failing request. |
