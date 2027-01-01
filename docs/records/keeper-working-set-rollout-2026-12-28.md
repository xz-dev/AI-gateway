# Keeper metadata headroom rollout — 2026-12-28 UTC

Keeper `d80d55382ba5d950619c03e9a02b167b340717e4` is live. The [reproduction](keeper-working-set-2026-12-27.md) explains why a retained parent could fail to acquire a temporary read pin. The old logs cannot attribute every 503 to that branch.

[Compatibility run 52226468039](https://github.com/xz-dev/AI-gateway/actions/runs/52226468039) passed ten default rungs with eight pinned images, seven zero-swap cgroups and zero restarts. Artifact 18020964928 yielded lock SHA-256 `49fd520d3a5b0f46915db1795a0ee474a5b1dc563b7463ab1726d7ea97553b5d`. The December 26 baseline matched all seven corresponding production images before the change. The November 28 lock on the working branch did not. Only Keeper changed against the December baseline. The isolated promotion preserved the measured hashes: hosted isolation and runtime guards differed from the local ladder, and the promoted Compose default changed to the new pin.

After the [AISIX recreation](aisix-eries-retirement-2026-12-28.md), a fresh guarded preview found only a Keeper image change. Four samples ten seconds apart showed 22/22/24/22 established sockets with empty queues. Apply ran 05:14:38–05:16:58. The replacement started at 05:16:11. Interruption duration and lost turns were not measured. Docker reported the approved index as image ID and the verified linux/amd64 child as manifest descriptor. The engine did not expose the OCI config digest directly. The revision, health, namespace, three writable volume identities and 49 protected peers matched. The final preview required no activation. Temporary renderer inputs were removed and the lock released.

The previous image and new transaction snapshot were verified. One historical record lacked owner/service metadata at deployment. `ops/scripts/host/component-lock.py` reads both fields before filtering by service. Isolated tests with the unchanged guard accepted valid history and refused either missing field. At 05:35:33 UTC, a read-only check found one of 71 transactions with `owner.component` but no `owner.service`. It predates this deployment, names another component and has no snapshot. Exactly one successful transaction matches this Keeper deployment. The historical writer is unknown. Standard rollback planning will refuse this history before mutation; stale-lock recovery does not apply. No live rollback was attempted and no history was rewritten. A rollback cannot restore in-memory continuations.

## Corrected cumulative observation, 05:16:11–12:46:11 UTC

The first parser expected `previous` immediately after `status`. It omitted 37 valid turns with an intervening `code` field: 12 additional 400s and 25 additional 502s. The corrected parser and an independent status check agreed on 6,408 WS turns (6,342 status 200, 15 status 400, 51 status 502). All 3,984 turns with a parent avoided 503. No WS 429 or `working_set_unavailable` marker appeared. All 7,177 lines were accounted for, including 14 HTTP turns and 755 non-turn records. The store peaked at 6,355 entries, below the 9,311–9,313 incident range. A WS 200 can include `response.incomplete`; it does not prove exact recall or delivery of a terminal event.

## Follow-up through 16:18:06 UTC

The next non-overlapping window added 1,704 WS turns, including 1,113 with a parent. The corrected parser and independent status check agreed, with no excluded turn records. Across both windows, 8,112 WS turns included 8,023 status 200, 20 status 400 and 69 status 502. None of the 5,097 parent-bearing turns returned 503. No `working_set_unavailable` marker appeared. The same Keeper instance reached 8,038 entries without restart or OOM kill. Neither the 9,000 nor the 9,311 pressure band had observations.

The next 80 minutes through 17:38:06 added 529 WS turns. Of 314 parent-bearing turns, all 306 with status 200 were stored; seven returned 502 and one returned 400. Cumulatively, none of 5,411 parent-bearing turns across 8,641 WS turns returned 503. The store peaked at 8,555 entries without a restart. Both pressure bands still lacked samples.

## First observations at 9,000 aliases

From 17:38:06 through 19:20:13 UTC (exclusive), the same instance logged 541 more WS turns. Of 440 with a parent, 423 returned 200 and were stored; 17 returned 502. Cumulatively, 5,851 of 9,182 WS turns had a parent and none returned 503. At 9,000 or more entries, all 68 parent-bearing turns returned 200 and were stored. The other 11 turns included six 502s. The peak was 9,072, so the 9,311 comparison band still had no observations.

## Historical alias count reached, 2026-12-29 UTC

From 19:20:13 on December 28 to 03:17:29 on December 29 (exclusive), the same Keeper instance logged 508 additional WS turns, including 212 with a parent. The store reached 9,571 aliases. At 9,311 or more, all 82 parent-bearing turns returned 200 and reported storage. The five 502s among 263 turns in this band had no parent. Across all windows, zero of 6,063 parent-bearing turns returned 503 (9,690 WS turns total). This meets the entry-scale comparison only, not proof of equal metadata pressure or exact recall.

## Interpreting the pressure comparison

At `d80d5538`, `store_entries` counts committed response aliases and `store_bytes` measures live payload. Neither reports available metadata, socket pins, concurrent read pins or evictions. `/metrics/capacity` describes the separate ticket ledger. The 9,000 and 9,311 bands compare alias counts only. The [offline reproduction](keeper-working-set-2026-12-27.md) varied free metadata (127 versus 128 bytes) and concurrent reads directly.

`previous=true` does not prove local lookup: a socket pin can supply the parent, and an unknown native parent may be forwarded (`ws_native.go:856–894`). Some HTTP failures return before logging (`keeper.go:195–227,530–547,680–696`). Report logged WS outcomes separately from HTTP availability and exact recall. Entry growth alone cannot establish an eviction count.

## Earlier overlapping samples (original parser, superseded)

Through 05:25:57, the original parser counted 184 WS turns, all 200, including 92 with a parent. Eight WS-tagged lines did not match that parser. There were no restarts or OOM events. The store ranged from 2 to 197 entries versus 9,311–9,313 at the last pre-switch refusals. This is not a comparable warm-cache measurement. At 05:24:45 the dedicated four-turn recall probe stopped before connecting because its gateway environment was absent. Neither same-socket nor new-socket exact recall is established by this sample.

The overlapping 05:24:21–05:39:21 UTC window contained 395 parsed WS turns (393 HTTP 200, two 502, no 503), including 299 with a parent and no parent-bearing 503s. Three WS-tagged occurrences did not match the original parser. The log cap was not reached. The store grew from 159 to 551 entries, with no restart or OOM. At readback, 18 established sockets had empty queues. The prior incident's parent-bearing denominator is unknown. Do not add overlapping samples, infer the cause of the 502s, or treat the growing cache as equivalent to the prior pressure.
