## Evidence review — 2026-12-25

The [design](design.md) records the scaled Pi timeout despite four Pongs. The isolated proxy started at `09fb8de`. With injection disabled, the three startup cases, mid-turn gap and late-error tests all failed as expected; enabling it passed all five. A separate loopback check also passed binary exclusion and byte-identical terminal usage. `websocket_keepalive_test.go` covers the 8 MiB + 1 compressed fragmented create, cancellation, shutdown and overlapping turns. The tracker bounds inspection to 4 KiB. The proxy logs counts and paths, not payloads or query strings. See the [reviewed release](../../../docs/records/responses-keepalive-offline-2026-12-25.md) and [production readback](../../../docs/records/responses-keepalive-production-2026-12-25.md).

## 1. Reproduce and bound the change

- [x] 1.1 Start an isolated proxy branch from the verified deployed source and reproduce the silent-start failure against the unchanged Pi client and a loopback model. Record the single create, successful Pongs, absence of application output and timeout. Use scaled durations in CI.
- [x] 1.2 Add failing proxy tests for startup silence, a mid-turn gap and a late error. Assert the exact OpenCode text frame, no sequence, one upstream request, no usage changes and no messages after a terminal event.

## 2. Implement in the keepalive proxy only

- [x] 2.1 Add the default-off option, route checks and bounded turn tracking. Test all three Responses routes without custom headers, disabled mode, idle connections, unrelated WS paths, binary and ambiguous input.
- [x] 2.2 Serialize the 25-second idle heartbeat with existing message delivery. Verify fast response races, multiple turns, cancellation, error, shutdown, compression, fragmentation, sustained backpressure and a request above 8 MiB. Confirm no payload-sized allocation or late heartbeat.
- [x] 2.3 Keep counters distinct and document the option, protocol reference, limits and rollback. Verify no raw messages, query data or credentials appear in diagnostics.

## 3. Verify compatibility and prepare handoff

- [ ] 3.1 Run formatting checks, `go vet ./...`, `go test -race ./... -count=1`, `go build ./...` and the existing SDK SSE regression. Verify that toggling `WS_RESPONSES_KEEPALIVE` preserves Ping/Pong and background cursor semantics. For bodies above the old 8 MiB inspection threshold, compare decoded request bytes, upstream request count, SSE comment eligibility and terminal events with the option off and on. Both settings must forward each test request exactly once. Complete, valid foreground streaming JSON may receive neutral SSE comments in either mode. Do not inject comments for background requests, invalid bodies or cursor-based GETs.
- [x] 3.2 Repeat the loopback control with unmodified official and downstream Pi and another Responses WS consumer. Check startup, mid-turn silence, terminal delivery, late 504 handling, cancellation, absence of replay and socket reuse. Report any untested or incompatible client.
- [x] 3.3 Run `openspec validate --all --strict`, review the proxy-only diff and report evidence separately from publication and live acceptance. Do not change production without a new reviewed window.

**Local follow-up:** [Three-host and independent SDK matrix](../../../docs/records/keepalive-offline-recheck-2026-12-26.md). Both Pi entry points passed 24/24 cases per setting. Raw text and OpenAI Node ResponsesWS passed 7/7. The matrix covered one heartbeat interval.

The 8 MiB threshold applied to body inspection, not request admission. In the `8cd2378` loopback comparison, each 8,388,633-byte foreground case (identity and gzip) received one neutral SSE comment per setting. Background, trailing-garbage and cursor GET cases received none. Each case reached the origin once per setting. Decoded POST bodies, terminal sequence 42 and seven usage tokens matched across settings.

Leave 3.1 open. These local checks do not establish [deployed client, public ingress or Bot acceptance](../fix-responses-neutral-keepalive/tasks.md).
