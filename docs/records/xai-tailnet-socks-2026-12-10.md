# xAI tailnet SOCKS proxy

UTC window: 2026-12-10 02:50Z–02:55Z. No CPA recreate. `cli-proxy-api` start time stayed `2026-12-08T03:18:42Z`.

Added two services to the private Compose override only:

- `xai-tailnet-proxy`: official `tailscale/tailscale:stable` image, digest `sha256:72c1e19e0aedca96b8533bbb0b4368564410ff20b17e53b804eb6c1f04a31be4`, userspace networking, SOCKS on container port 1055, exit node taken from the private override.
- `cpa-xai-socks-relay`: existing socat image. Listens on the CPA-facing network and forwards to that SOCKS port.

The Tailscale container does not share the CPA namespace. That namespace has no default route, so the client could not reach the coordination server from there. The relay reuses the existing CPA-facing network, so the namespace owner was not recreated.

Auth key file: `data/tailscale-xai/auth.env`, mode `0600`. It is empty. Until `TS_AUTHKEY` is set, the container sleeps and does not log in.

At 02:59Z the single xAI auth file gained `proxy_url` pointing at the new SOCKS relay. Backup: `.ai-ops-state/xai-auth-proxy-20261210T025934Z/`.

At 04:41Z the live CPA config gained `oauth.request-scoped-errors.xai`: HTTP 403 bodies matching the two refusal phrases use action `stop`. The process reloaded the file and reported `oauth-request-scoped-errors[xai]` added. CPA was not recreated. Backup: `.ai-ops-state/cpa-xai-error-rule-20261210T044126Z/`.

At 04:05Z the operator installed the auth key and restarted the proxy. The node was Running and its exit node was online. A Docker healthcheck was then added and the container recreated once. It reports healthy only when local health, the SOCKS listener, and the configured exit node are all up. `gateway-recovery.py` may restart only that service after three failed probes, with the existing cooldown and hourly cap. `cli-proxy-api` was not recreated.

Rollback: restore `compose.override.yaml` from `.ai-ops-state/xai-tailnet-20261210T025006Z/`. That copy predates both services. No other service was recreated.
