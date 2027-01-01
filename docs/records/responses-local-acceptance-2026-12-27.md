# Local Responses acceptance — 2026-12-27

## Decoder admission

The proxy's two decoder slots protect active compressed uploads. In `8cd2378`, the streaming upload path deferred decoder close until the response ended. Even after the synthetic origin had consumed both bodies, a new 128-byte compressed request received `503 upload decoder busy` in 12/12 trials with two 8 KiB gzip or Zstd uploads. The response was either waiting for headers or already streaming. No rejected probe reached the origin. With 2 KiB compressed bodies or uncompressed controls, 0/24 probes were rejected. This local reproduction does not identify a particular production request.

Proxy `d812346` releases the decoder and slot on verified HTTP body EOF. It keeps the original two-slot and size limits. The regression holds two deflate uploads open after their codec trailers. The third compressed request must receive 503 and make zero upstream calls. After both HTTP bodies end, one response is still waiting for headers and one is streaming; the same probe must get 204 and reach the origin exactly once. Applying only the new tests to `8cd2378` produced 503 instead and retained the decoder. The fixed proxy passed formatting, vet, build and all 297 race-test results. No client retry was added.

## WS reset attribution

Companion `b914f87`, Node 26.15.1 and synthetic loopback only. Each host ran 11 cases: both provider entry points with five strict WS faults, plus auto with handshake hangup. No fallback POST or recovery GET occurred. Counts are server-observed attempts, not billed executions.

| Injected fault | Upgrades requested | Creates received | Result |
| --- | ---: | ---: | --- |
| Close before upgrade reply | 4 | 0 | Connection error |
| TCP reset before upgrade reply | 4 | 0 | Read reset |
| Reset each time after receiving create | 4 | 4 | Execution unknown before first event |
| Reset after partial text | 1 | 1 | Replay stopped |
| Reset after first create, then three handshake hangups | 4 | 1 | Same final connection error as zero creates |

Published Pi 1.10.0 and fork `a499f530ec` both rendered the exact `socket hang up (ECONNRESET)` suffix in the first and last rows, but `read ECONNRESET` for the explicit handshake reset. Locked 0.84.2 omitted the nested cause from the final connection error; Node recorded it. The four-attempt text reflects the initial attempt plus three scheduled waits, not a count of accepted creates. The final error alone cannot authorize resubmission. No production attribution or retry-policy change.

## Other independent controls

- Keeper `1beb7ad` adds a fake-clock simultaneous-claim test. At +90 seconds one GET replays event zero, the other is refused. With no new delivered progress, +301 seconds finds a cancelled producer, expired task and 404. Five focused groups passed 25 race repetitions each. This does not prove ownership of a new Pi invocation.
- Gateway `086780a` adds 19 synthetic capacity fixtures (10 differential, 9 rejection-parity). All 19 round-tripped as raw bytes and passed Ruff. Component-level replay and production-equivalent capacity gates are separate.
- Catalog rollback remains blocked. An isolated archive of `6e95dcb`, the parent of `83a4b06`, still showed one stale row after a mocked empty 404 and after offline credential rotation. This is local listing visibility, not gateway access.

No production deployment, restart, image update, live account change or paid inference was part of these checks.

## Integrated follow-up

- The [unmodified Open Responses suite](https://github.com/openresponses/openresponses/blob/dce9ddb91921427c2ba06901c7dfaf0cc7056799/src/lib/compliance-tests.ts) ran under Bun 1.5.0 with Zod 3.25.76. The harness verified the upstream Git blobs for the runner, SSE parser, CLI, package and 111 generated schemas. Its synthetic origin implements HTTP, streaming, compaction and native WS responses, rejects unresolved parents, and rejects unmatched function outputs. This checks protocol behavior, not model quality or the production storage override.
- Keeper `55044af` passed 16/17. A failed `store:false` continuation left its private parent pinned. The retry reached the origin as an expanded third frame. On `556e4ab` the same test saw two frames and a local `previous_response_not_found` on retry. All 10 browser-compatible templates (one schema-only) and 7 CLI WS templates passed. The pin is released only after an upstream `error` or `response.failed` on a native continuation that actually used it. Keep the charged ID until replacement or disconnect. Independently stored parents and the effective store override remain usable. The routed WS-to-HTTP path did not change.
- With the origin deliberately accepting unknown IDs, 15/17 passed. Reconnect with `store:false` and the unknown-parent case depend on upstream rejection of foreign IDs. The eviction case still passed. The real upstream and deployment configuration were not tested.
- Keeper: 25 focused race tests passed. Full non-race: 619 passed, one cgroup-v2 reader skip. Under umask 077 a test's intended 0755 directory was actually 0700. `bc7aa70` sets the fixture mode explicitly; both 022 and 077 passed. Production checks did not change.
- Companion `08e1042` retains an earlier uncertain WS dispatch across later handshake failures without copying prior messages or changing retries. Both methods failed the old mixed-fault assertion before the fix. Stock and fork 1.10 each passed six focused controls. `063be27` tested same-input, same-session siblings through real Keeper and relay: separate proofs and cursors, one GET per sibling, no cross-cancellation, no repeated text and no late cancel. Proxy `6124a15` removes response IDs from access and WS-open paths. Its 298 race results passed. A network-disabled run of the published amd64 image reproduced the pending-EOF 503/zero calls and post-EOF 204/one call, and checked that a synthetic lookup ID stayed out of access logs.
- The combined client run passed 507 tests with seven host `prepareRequest` skips. Focused durable tests passed 22/22 on the rebuilt fork and 15 with the same seven skips on stock. `126f9a1` reopened a serialized v2 branch with the option unset and a new provider. Both entry points on each of three hosts sent the full unchanged SSE history with no parent and left the saved messages intact (6/6). This does not establish ownership across separate Pi invocations.
- Companion `01fb7c9`, gateway `943b6d6`: `OPENAI_API_EXTENSION_UNCONDITIONAL_CATALOG_REFRESH=1` restores compatible offline rows without a request. On each front, unchanged online refresh returned 200 without a validator and compiled once. After revocation both showed zero rows. The matrix still exits 2 for the legacy `004e107` control on both fronts. The switch avoids conditional refresh; it is not a historical binary rollback.
- `7d82f5d` adds a tracked deployment input check for CI-only memory settings and the compliance acknowledgment. The seven capacity discovery tests passed. This static guard cannot prove runtime isolation or safe full-chain execution.
