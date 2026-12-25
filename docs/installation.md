# Installation

Step-by-step first installation and the Cloudflare Tunnel setup.

## Quick start

Requirements: Linux with `/dev/net/tun`, either Docker Engine with Compose v2.33.1+ or rootless Podman with a Compose provider, OpenSSL, and a remotely managed Cloudflare Tunnel. Scripts automatically select a running Docker or Podman engine; no `docker` compatibility shim is required. The same Compose uses only container-local shared namespaces, temporary route-setup capabilities, virtual DNS, and the TUN device; it never changes host firewall or routing state.

In an unprivileged Proxmox LXC, enable `nesting` and `keyctl`, and pass `/dev/net/tun`. Delegate cgroup controllers at boot: see [OpenRC hosts](gateway-health-and-recovery.md). Remote Ansible management requires the host Compose to match the pinned renderer, `ai_ops_compose_renderer_version`. If the distribution ships another version, install the pinned plugin under `/usr/local/lib/docker/cli-plugins/`. Another Compose version can compute different configuration hashes, so the first `up` after the change may recreate every container. This happened between 5.6.1 and 2.40.3.

```bash
git clone --recurse-submodules https://github.com/xz-dev/AI-gateway.git "$HOME/AI-gateway"
cd "$HOME/AI-gateway"
./ops/scripts/init.sh
```

`init.sh` generates private values without printing them. It refuses to overwrite an existing `.env`, CPA config, or AISIX runtime file. It creates `services/routing/aisix/config.yaml` and `services/routing/aisix/resources.yaml` behind a mode-`0700` directory, plus mode-`0600` `services/routing/aisix/caller-keys.json` for operator use.

1. Replace `ADMIN_EMAIL=admin@example.invalid` in `.env`.
2. In Cloudflare Dashboard, create a remotely managed Tunnel and replace `CLOUDFLARED_TUNNEL_TOKEN` in `.env` using an editor that does not expose it in shell history. Keep `.env` mode `0600`.
3. Replace the example model entries in private `services/routing/aisix/resources.yaml` with the approved concrete CPA targets and logical routes. Keep one CPA provider key, reuse each concrete target as one direct model, and give Sub2API only the logical IDs it is authorized to expose. Configure CPA-backed Sub2API accounts with Base URL `http://cli-proxy-api:8317/v1` (the relay to the inner models gateway), the private `sub2api` caller key from `services/routing/aisix/caller-keys.json`, boolean pool mode, bounded retry, and account WS mode `off` after the front bridge is live. Never print either caller key.
4. Review the built-in control-plane rules in `data/egress-proxy/policy.json`, add only the deployment-specific provider or optional-feature destinations you need, then render it. This ignored runtime file is created only when absent, so repository upgrades never merge into or replace the user's allowlist:

   ```bash
   ./ops/scripts/init-egress-proxy.sh
   ```

   The generated policy allows only the exact CPA and Sub2API control-plane `GET` requests documented in [Egress policy](egress-policy.md); provider, OAuth, plugin, private-sidecar, and user-defined egress remains denied. Use `tls: "bump"` with explicit methods and anchored POSIX path expressions. Use `tls: "splice"` only when preserving end-to-end TLS behavior is required; splice entries cannot enforce HTTP Host/path.
5. If production uses an optional provider-sidecar, add an explicit non-floating version-tagged `PROVIDER_SIDECAR_IMAGE`, non-root `PROVIDER_SIDECAR_USER`, and `PROVIDER_SIDECAR_API_KEY` only to the ignored `.env`. Initialize dedicated internal TLS, generate the ignored transport override, then add the image-specific environment, mounts, command, and healthcheck to that private override:

   ```bash
   ./ops/scripts/init-provider-sidecar-tls.sh
   ./ops/scripts/init-provider-sidecar-override.sh
   ```

   The public contract is intentionally narrow: the sidecar is OpenAI-compatible at `/v1`, listens on plain HTTP port `8080` inside its shared tunnel namespace, publishes no host port, runs as the declared non-root user, and obtains all Internet access through TUN → relay → Squid. The generator does not know or store any vendor-specific runtime setting.

6. Validate, prepare the empty bridge spool, then start. AISIX, Sub2API, CPA, keeper and bridge consume the published compatibility-lock images; the independent AISIX status image retains its own version. Keepalive and model-catalog remain local builds. `init.sh` stays offline: the separate **mandatory first-start prerequisite** below requires the selected local engine and may pull the locked Alpine preparation image.

   ```bash
   git submodule update --init --recursive
   ./ops/scripts/validate.sh
   source ./ops/scripts/container-runtime.sh
   "${AI_GATEWAY_COMPOSE[@]}" pull cli-proxy-api postgres redis sub2api aisix aisix-status apisix cloudflared openai-api-cache-keeper responses-ws-sse-bridge
   ./ops/scripts/prepare-bridge-spool.sh
   "${AI_GATEWAY_COMPOSE[@]}" up -d --build
   "${AI_GATEWAY_COMPOSE[@]}" ps
   ```

   Run preparation **before any container references the bridge volume**, with no concurrent Compose/runtime operation. Use the same `COMPOSE_PROJECT_NAME`, env file and `AI_GATEWAY_COMPOSE_OVERRIDE` for preparation and startup. The helper derives the named volume from rendered Compose, requires a local disk volume with no driver options, and initializes only an empty directory to UID/GID `65534`, mode `0700`. Compose mounts it with `volume.nocopy: true`.

   Running or stopped references, any entry (including hidden legacy files), symlinked/unreadable engine paths, remote engines and unsupported volume drivers fail closed. The helper neither deletes files nor migrates old volumes. On Podman it creates new volumes with explicit owner metadata; older volumes still marked for automatic owner initialization require a reviewed manual window. Existing nonempty volumes require separate inspection/backup/migration, not this prerequisite. The helper must run on the engine host with safe path-metadata access (rootless Podman uses its existing user namespace); inability to establish that access is a refusal, not permission to change a private deployment.

   For local **rootful Docker**, a Docker-group user can access the daemon but still lack permission to inspect `/var/lib/docker/volumes`. As the normal rootful operator, invoke the prerequisite explicitly with host-path access:

   ```bash
   sudo -n env AI_GATEWAY_RUNTIME=docker ./ops/scripts/prepare-bridge-spool.sh .env
   ```

   For a custom project/override, also pass the same `COMPOSE_PROJECT_NAME` and `AI_GATEWAY_COMPOSE_OVERRIDE` values explicitly through `sudo env`; do not rely on sudo preserving them. If noninteractive authorization is unavailable, stop and obtain the required operator access—do not weaken checks or change Docker's data-root permissions. The helper never elevates itself. **Rootless Podman stays unprivileged**; do not use sudo and accidentally select a different engine/store.

   This fixes fresh bridge spool compatibility only. It does **not** enable the complete production capacity ledger, inner-hop spools, flags or resource overrides; see the [open capacity limitations](records/maintenance-capacity-closeout-2026-11-09.md).

   Do not rely on `--wait`: rootless Podman installations without automatic healthcheck scheduling (for example OpenRC) may leave health at `starting`. `./ops/scripts/validate.sh` performs explicit runtime probes instead of relying on engine health timers.

## Before the first live request

Check [account, route and timeout settings](upstream-configuration.md) against the deployed versions. Do not use a public template as the desired configuration of an existing installation. Check the [OpenRC boot prerequisites](gateway-health-and-recovery.md#openrc-boot-with-tailscale-published-docker-ports) before rebooting a host with Tailscale-bound ports. For upgrades, review the [renderer and rollback pitfalls](records/sub2api-first-output-2026-12-23.md) and [stream delivery checks](records/responses-timeouts-2026-12-24.md).

## Cloudflare Tunnel

Create a Public Hostname in Cloudflare Dashboard with this origin service:

```text
http://apisix-ingress:9080
```

Do not point the Tunnel directly at Sub2API or CPA. Configure a Cache Rule that bypasses cache for the API hostname. Cloudflare-side changes remain operator-owned; this repository stores no account ID, tunnel ID, hostname, or token.

Keep the public WSS listener separate from the tunnel's outbound transport. `auto` can use QUIC over UDP 7844 or fall back to HTTP/2 over TCP 7844. Check the selected protocol and egress policy, not just `/ready`. A WS close alone is not proof of tunnel loss. See the [transport rollout](records/cloudflared-auto-2026-12-24.md).

The Compose service uses Cloudflare's supported `TUNNEL_TOKEN` environment variable. This is portable across Docker Compose implementations and avoids an unreadable UID-mismatched file secret. Docker daemon administrators can inspect container environments, so protect daemon access as root-equivalent. No local `cloudflared` ingress file is needed because hostname routing is managed in Cloudflare Dashboard.
