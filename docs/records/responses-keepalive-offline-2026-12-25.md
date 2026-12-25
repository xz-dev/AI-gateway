# Responses keepalive proxy: offline handoff, 2026-12-25

**Not deployed.** The proxy source is published on `maintenance/transparent-ws-write`. No production preview or rollout ran. The proxy does not add inference retry, storage or replay. Use the pinned source rather than combining individual worktrees: two test fixtures and the README changed during integration.

## Reproduce the reviewed source

- Repository: `services/middleware/ai-sse-keepalive-proxy`, base `09fb8deb7b0f1aa79978ec845ac12e77b828e6fe`.
- Reviewed source `763af6776e68d1169241710f9efc4958e4ba6ac3`, Git tree `aca8706d73cc1b3c8f4a70cad5508e12665cc80e`. The first CI run correctly stopped because the maintenance workflow used an exact file list that omitted nine changed paths.
- Publication revision `4d5005aaae96549b8023e9f9bd576d76b1743e7f`, Git tree `b9e966b3583c45d4c58c801b752e242228f82c12`. Only the workflow file list changed. Confirm with `git diff --name-only 763af67..4d5005a` in the proxy checkout.
- Added files: `compression.go`, `jsonscan.go`, `jsonscan_test.go`, `early_response_test.go`, `websocket_interrupted_test.go`, `websocket_keepalive_test.go`. Dockerfile must copy both new runtime sources. Retain the pinned coder/websocket PR 579 replacement until a released version passes the same interrupted-message checks.

## Evidence and limits

A clean restore reproduced the tree and identical static binary. Host Go 1.27.5 with race detection and pinned Go 1.26.7 (offline, CGO disabled) each passed 293 tests including subtests. Module verification, vet, Python SDK (6), regular/error/fault/large loopback groups and independent integration review passed. The early-response fixture half-closes the TCP write side to avoid a reset over unread upload bytes. The compressed interruption test checks a masked upstream 1001 Close with no reason even if the Go reader returns `net.ErrClosed`.

The unchanged plugin `5d6e1c5` ran `stream` and `streamSimple` with stock Pi 1.10.0, a fork 1.10.0 build and locked 0.84.2. Six concurrent calls per setting waited 26.8 seconds before the first upstream event. Each created one response, finished normally, had no synthetic content, and received two Ping/Pong pairs. Application messages per connection: one enabled; zero disabled. This is not a public ingress test or proof of cross-transport recovery.

Two concurrent Zstd uploads expanding to 15,728,666 bytes each paused behind a slow reader. A third got 503 without dispatch. Both originals completed once. Observed process high-water RSS was 13,036 KiB with `GOMEMLIMIT=96MiB`; this synthetic case does not guarantee a production memory ceiling. The reviewed proxy README describes admission and error boundaries. The immutable-tag guard passed 9 cases; strict OpenSpec validation passed 25 items.

## After separate rollout authorization

1. Recheck source, approved image provenance and immutable digest. Preserve the prior digest, effective private settings, service identities and rollback snapshot. Publishing the source can trigger image builds: do not push the gateway branch as a preview.
2. Use the [guarded component rollout](../ansible-operations.md#guarded-component-rollout) from `ops/ansible/`: `ansible-playbook playbooks/deploy.yml -e component=ai-sse-keepalive-proxy --check --diff`. Require only the reviewed proxy change. Do not bypass a refused environment or Compose change. No Keeper, APISIX, route, timeout, client, namespace-owner or account changes.
3. `WS_RESPONSES_KEEPALIVE` defaults off. Activation requires separate approval, an allowed environment diff and existing WS termination (`WS_PING_INTERVAL > 0`). A binary rollout alone does not enable the 25-second message. Check active sessions and approve interruption and the exact plan digest before apply.
4. Read back image, settings, listener health, namespace and unrelated container identities. Check public Cloudflare and Tailnet separately with approved synthetic probes. Verify real background/resume statuses, early 413/504, no duplicate creates, intact terminal/tool events, no inserted data in split SSE fields, and no idle/post-terminal WS injection. Record UTC timing, interruption, errors and memory. No paid request without authorization.
5. Stop on drift, lost terminal, duplicate dispatch, invalid UTF-8, slot leak, unexpected status, pressure or health failure. For an isolated WS injection problem revert the flag through the approved path; this does not undo decoding or SSE changes. For a binary regression preview `ansible-playbook playbooks/rollback.yml -e component=ai-sse-keepalive-proxy --check --diff`. Use the owned transaction snapshot and a **fresh approved rollback digest**. Never overwrite independent drift. Repeat readback, health and route checks; record residual failures and verify a clean preview.
