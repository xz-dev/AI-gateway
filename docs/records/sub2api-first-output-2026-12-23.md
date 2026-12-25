# Sub2API first-output guard — 2026-12-23 (UTC)

## Production

The guarded `sub2api` deployment ran 15:31:14–15:32:57 UTC. The replacement started at 15:32:32. The operator approved the preview and in-flight stream interruption. Before activation, three connection samples ten seconds apart showed 6/7/6 established application sockets, none queued. Actual interruption and interrupted requests were not measured.

Only `GATEWAY_OPENAI_FIRST_OUTPUT_TIMEOUT_SECONDS` (120) and `GATEWAY_OPENAI_HIGH_EFFORT_FIRST_OUTPUT_TIMEOUT_SECONDS` (240) changed. Both were read back on the healthy container, restart count zero. Image digest unchanged (`sha256:fed08b1c17c2eb0b99e9f832db1dacf7a3f3d1a541807a68dddd53e5209ac0a7`). The transaction confirmed 49 unchanged neighbors. CPA remained at `fe7139b626`. No account settings changed. No paid inference probe was run; this verifies the configuration, not the user-visible latency distribution.

The pinned renderer needed an existing relative `env_file` from another service. The approved temporary private controller copy was hash-checked, then removed. `config --quiet` passed from either directory; `config --no-path-resolution --format json` failed outside the project root. Use the matching configuration root for candidate and live rendering. Rollback snapshots contain the three front files, not the live external env files: use the deployment root as their project directory. Keep env files private and do not print the rendered configuration.

Rollback: use the guarded `sub2api` transaction snapshot with `playbooks/rollback.yml -e component=sub2api --check --diff` from `ops/ansible`. Require a fresh rollback digest and approval before applying. Check image, health, prior environment and neighbors again.

## Later changes — 2026-12-24

The no-account-change statement above applies only to the first-output rollout. A later approved admin API update kept pool mode enabled and the same-account retry count explicitly zero on eight confirmed CPA-backed OpenAI API-key accounts. The [status list](../upstream-configuration.md) was read back, with WS mode off and passthrough disabled. The non-CPA control did not change. The handler checks were local; they did not prove live outage behavior. Restore only reviewed fields through the admin API after a fresh full read; an image rollback does not restore panel settings.

The [next window](responses-timeouts-2026-12-24.md) superseded 120/240 with 300/360 and changed the separate AISIX stream budget. Retain the original values above as deployment history.

## AISIX activation — 2026-12-23 UTC (Dec 24 local)

The candidate removes the two retired GPT direct models and their references. Both aggregates retain a single Codex target. All 49 remaining direct models explicitly disable cooldown. A structural comparison against the prior resources found no other changes. A local replay with AISIX `895f967c` and mock CPA verified fallback on 503 with Retry-After followed by primary selection on the next request. Two consecutive single-target overloads both returned 502 without calling a retired target.

The original relay probe lacked the configured Admin credential (401). The operator authorized the status service's existing management identity for read-only verification. Preflight returned 77 matching models and the native inventory preview passed. The operator approved the expanded diff, interruption and recovery. Three established connection samples were 3/3/4 with no queued bytes. Ansible ran 23:02:17–23:03:13 UTC, omitting the optional relay probe in favor of the authenticated full comparison. Only AISIX was recreated. At 23:03:02 the new container started with the same image. All 49 neighbors retained their identities. Admin GET returned 200 and all 75 models matched the approved fields, including 26 routes and 49 disabled cooldowns. The protected predeploy file matches the old hash. Restore it and reactivate under the approved recovery procedure if needed.

The change interrupted live traffic. One Astra Responses call returned 502 at 23:02:59. Three failures on the shared memory model during recreation triggered Sub2API's unchanged 10/45-second model cooldown. From 23:03:01 to 23:03:39, 53 memory Chat Completions requests returned 503 (40 consolidation, 7 reflect, 6 fast). All three aliases and Astra subsequently recorded 200 responses. This interval is distinct from the earlier tunnel interruption at 22:51:05 UTC. No synthetic inference traffic was generated.
