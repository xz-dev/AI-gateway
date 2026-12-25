# AISIX

**Where:** Compose service `aisix` in the `aisix-netns` namespace. It has no Internet or Squid edge; it reaches CPA only through `aisix-cpa-relay`. Its callers are Sub2API, apisix-models and model-catalog (read-only), each through its own relay.

**What:** [AISIX](https://github.com/api7/aisix) maps logical model IDs to ordered lists of concrete CPA targets, with bounded fallback within each request. CPA owns credential cooldown. Its single `*` row is the priority fallback: any ID without an exact row, route or narrower glob goes to CPA unchanged. Compose runs the official release image pinned by `AISIX_IMAGE`. This directory holds the public examples `config.example.yaml` and `resources.example.yaml`, plus a patched source build ([`Dockerfile`](Dockerfile), [`VERSION`](VERSION), [`patches/`](patches/)) that `publish-aisix-images.yml` can publish when a fix is not yet in a release.

**How:**

- `./ops/scripts/init.sh` creates the private `config.yaml`, `resources.yaml` and `caller-keys.json` here (gitignored).
- Edit the private `resources.yaml` with concrete targets and logical routes, then deploy it with `ansible-playbook playbooks/deploy-config.yml -e component=aisix` from `ops/ansible/`.
- The template uses `upstream.stream_timeout_ms: 120000`; the [production rollout](../../../docs/records/responses-timeouts-2026-12-24.md) uses `360000`. This bounds stream startup and gaps, not total generation time. No playbook manages `config.yaml`. In an approved window compare the mounted, host and controller files, back up both copies, preserve live bind mounts by writing in place, and recreate only `aisix` with `--no-deps --no-build --pull never --force-recreate`. Verify the listeners, effective inventory, image and neighbors.
- Guides: [upstream configuration](../../../docs/upstream-configuration.md), [add an OpenAI-compatible provider](../../../docs/add-openai-compatible-provider.md).
