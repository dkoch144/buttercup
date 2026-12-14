# Validating Buttercup with the Codex Gateway

Use harmless prompts and synthetic tool results to check the subscription path.

## 1. Verify gateway reachability

With the gateway running, check its health endpoint. For a host-only gateway:

```bash
curl -fsS http://127.0.0.1:8080/healthz
```

For native Docker Engine Minikube, check it from the node after selecting the private listener in [SETUP.md](SETUP.md):

```bash
minikube -p minikube ssh -- 'curl -fsS --max-time 5 http://host.minikube.internal:8080/healthz'
```

Expect `{"status":"ok"}`. With Docker Desktop, use the hostname you verified from Minikube. The health endpoint confirms reachability.

## 2. Verify text and tool responses

From the repo root, start a subshell so the bridge token stays scoped to the check:

```bash
(
  read -rsp 'Gateway bridge token: ' CODEX_GATEWAY_TOKEN
  printf '\n'
  export CODEX_GATEWAY_TOKEN
  export CODEX_GATEWAY_URL=http://127.0.0.1:8080/v1
  cd codex-gateway
  uv run --locked python examples/smoke_test.py
)
```

Replace `127.0.0.1` with the private listener IP if you configured one. Expect `Text completion passed` and `Tool round trip passed`. The script executes only an in-memory addition and sends its result back through the gateway.

## 3. Check an existing Buttercup deployment

For a fresh configuration, use `./scripts/setup-local.sh` to generate unique credentials. For an existing configuration, update `deployment/env` in place and keep it at mode `0600`.

Run these checks after the `minikube` profile is running and Buttercup is deployed. If you changed the URL or token, apply the edited `deployment/env` through the existing Helm release first. The [`up` target](../deployment/Makefile) in `deployment/` renders the env values and applies `buttercup-litellm-api-secrets`. Editing the file alone leaves the previous Secret in Kubernetes.

After the release update succeeds, restart the pods so they read the updated Secret. These commands target the default local Minikube profile and `crs` namespace:

```bash
kubectl --context=minikube -n crs rollout restart deployment/buttercup-patcher deployment/buttercup-seed-gen
kubectl --context=minikube -n crs rollout status deployment/buttercup-patcher --timeout=180s
kubectl --context=minikube -n crs rollout status deployment/buttercup-seed-gen --timeout=180s
```

Check the configured URL and send one text request through Buttercup's shared LLM client:

```bash
kubectl --context=minikube -n crs exec deployment/buttercup-patcher -c patcher -- printenv CODEX_GATEWAY_URL
kubectl --context=minikube -n crs exec deployment/buttercup-patcher -c patcher -- python -c '
from buttercup.common.llm import create_default_llm
print(create_default_llm().invoke("Reply with exactly: buttercup gateway works").content)
'
```

Expect the configured private gateway URL, then `buttercup gateway works` and an HTTP 200 in the gateway log.

| Symptom | Check |
| --- | --- |
| HTTP 401 | Compare the bridge token used by the client or pod with the token used to start the gateway. |
| HTTP 502 | Inspect the response detail for an invalid or empty function call. |
| HTTP 503 | Inspect the Codex error in the gateway terminal. Renew the login if it reports an expired session. |
| Connection refused | Confirm the gateway is listening on the private address reachable from the client. |
