## 1. Reproduce and bound the change

- [ ] 1.1 Start an isolated proxy branch from the verified deployed source and reproduce the silent-start failure against the unchanged Pi client and a loopback model. Record the single create, successful Pongs, absence of application output and timeout. Use scaled durations in CI.
- [ ] 1.2 Add failing proxy tests for startup silence, a mid-turn gap and a late error. Assert the exact OpenCode text frame, no sequence, one upstream request, no usage changes and no messages after a terminal event.

## 2. Implement in the keepalive proxy only

- [ ] 2.1 Add the default-off option, route checks and bounded turn tracking. Test all three Responses routes without custom headers, disabled mode, idle connections, unrelated WS paths, binary and ambiguous input.
- [ ] 2.2 Serialize the 25-second idle heartbeat with existing message delivery. Verify fast response races, multiple turns, cancellation, error, shutdown, compression, fragmentation, sustained backpressure and a request above 8 MiB. Confirm no payload-sized allocation or late heartbeat.
- [ ] 2.3 Keep counters distinct and document the option, protocol reference, limits and rollback. Verify no raw messages, query data or credentials appear in diagnostics.

## 3. Verify compatibility and prepare handoff

- [ ] 3.1 Run formatting checks, `go vet ./...`, `go test -race ./... -count=1`, `go build ./...` and the existing SDK SSE regression. Verify unchanged SSE comments, oversized passthrough, background cursor semantics and Ping/Pong.
- [ ] 3.2 Repeat the loopback control with unmodified official and downstream Pi and another Responses WS consumer. Check startup, mid-turn silence, terminal delivery, late 504 handling, cancellation, absence of replay and socket reuse. Report any untested or incompatible client.
- [ ] 3.3 Run `openspec validate --all --strict`, review the proxy-only diff and report evidence separately from publication and live acceptance. Do not change production without a new reviewed window.
