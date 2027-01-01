# Production component update — 2026-12-14 UTC

The operator approved immediate activation after verification, without waiting for low traffic. Each guarded apply used a fresh reviewed image-only plan, protected the other 49 containers and released its writer lock. Times below are controller start and finish, **not measured client downtime**.

| Component | Previous → live | Apply UTC | Running digest prefix |
|---|---|---|---|
| Redis | 8.12.0 → 8.12.2 | 10:31:27–10:35:44 | `7c001f908c1f` |
| Sub2API | 0.2.26 → 0.2.29 | 10:47:01–10:51:19 | `fed08b1c17c2` |
| CLIProxyAPI | 8.1.10 → 8.1.23 | 11:11:53–11:16:57 | `b541f5378711` |
| AISIX | 1.12.1 → 1.13.0 | 11:20:47–11:25:04 | `5725e39928d2` |
| Cloudflared | 2026.11.2 → 2026.12.0 | 11:31:40–11:33:15 | `cfe98613e211` |
| Tailscale userspace proxy | 1.104.7 → 1.106.5 | 11:37:11–11:46:09 | `9119cc18a8d3` |

## Evidence

- [Sub2API](https://github.com/xz-dev/sub2api/actions/runs/49258372139), [CPA](https://github.com/xz-dev/CLIProxyAPI/actions/runs/49246732599) and [AISIX](https://github.com/xz-dev/aisix/actions/runs/49246747530) published from source revisions `1c8afd4960`, `fe7139b626` and `895f967cd8`. Sub2API 0.2.28 was superseded before deployment. The 0.2.29 security scan passed with Go 1.27.5 and x/net 0.64.0. General CI was not green: unused-code lint failed and a macOS runner job was cancelled.
- The final private compatibility lock (SHA-256 `091108e9e81948c8ac097c7eb09c57f3ef38fb682eac445e3559f5d66be5a445`) covers run `20261214T101203Z-3435275` at harness `95f729dd5cbf`. All 10 default HTTP/WS rungs passed up to 256 MiB, with eight exact runtime digests and zero restarts. No nightly or 1 GiB claim.
- Redis returned PONG with successful RDB and AOF status. Sub2API was healthy, the migration ledger grew from 305 to 306, both provider checks accepted Ollama Cloud and neither monitor table contained that provider. Before downgrade, recheck all new provider usage, including disabled records, accounts, groups, quotas and composite routes. Do not rewrite the ledger.
- CPA registered both installed plugins exactly once; mapped library hash prefixes matched the approved releases. AISIX preserved all 77 compared model records. Both catalog views agreed on 517 IDs and Astra retained 500000/500000. Ordered fallback and single-attempt 413 were exercised offline, not through paid production inference.
- Cloudflared used the preloaded pinned image and registered HTTP/2 connections. Tailscale reported 1.106.5, Running, with unchanged online node and exit-node identities. No exit IP or paid xAI request was tested.
- Final check: 50 containers running, only the six selected identities changed, all six at zero restarts. Each immediate post-apply check showed no configuration difference or pending activation. Each rollback preview passed at that step; no rollback was applied. A later rollback requires a new preview against current state and separate review.

## Controller and recovery

The isolated controller added the Redis and private proxy profiles to the allowlist and inventory. Compose with `--no-path-resolution` required the correct working directory for relative `env_file` inputs. Rollback rendered snapshot files with the live project directory for those dependencies. The private input was verified against the host, not replaced with an empty file. The registry manifest inspection timeout alone was raised from 45 to 120 seconds after a successful 61-second lookup. These controller adjustments remain isolated; use the retained controller or reproduce them before the next transaction.

The controller preserved the existing live catalog CPU settings. After checking for concurrent edits, the regular private configuration was backed up and reconciled to all three live file hashes. Protected backups include a verified Redis SAVE snapshot, PostgreSQL custom dump with readable table of contents, online SQLite backup with integrity check and proxy state archive. They are not a production restore rehearsal. Keep the previous images and transaction receipts. No temporary API key was created.
