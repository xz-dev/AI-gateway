## 1. Verify integration prerequisites

- [x] 1.1 Exercise stock Pi and the fork with the real `pi-retry` extension and a synthetic provider. Record which host signals distinguish an outer retry from cancellation, a fork, a concurrent summary and an identical new prompt. Block cross-call enablement where identity or effect ownership is ambiguous.
- [x] 1.2 Document the opt-in handshake, authenticated operation proof, cancellation and expiry responses. Verify header handling through a local ingress, SDK and WS upgrade with no secret in logs, URLs or provider traffic.
- [x] 1.3 Define finite per-owner and global task, byte and reader limits. Check a capacity worksheet against the Keeper memory budget and verify the feature defaults to off.

## 2. Retain a foreground producer in Keeper

- [x] 2.1 Bind opt-in, retrieval and cancellation to the authenticated operation. Test missing proof, same-key siblings, different principals, rotated credentials and single-upstream mode.
- [x] 2.2 Separate the foreground SSE producer from its reader. Verify one upstream create, complete event recording and unchanged background, pre-ID, disabled and `store:false` behavior.
- [x] 2.3 Retain the dedicated auto WS upstream leg across downstream disconnect. Verify the bridge receives one create and no private WS event, and ordinary WS reuse remains unchanged.
- [x] 2.4 Support authorized GET from event zero or after a validated cursor. Test replay-to-live handoff, duplicate claims, offline terminals, upstream errors and truncated streams without synthetic success.
- [x] 2.5 Implement the 300-second detach deadline and authenticated cancel. Use a fake clock and race tests to cover failed reads, completion at +60, claims at +299 and +300, stale timers and a second independent disconnect.
- [x] 2.6 Enforce resource limits and release retained data. Test saturation, slow readers, cancellation, expiry and restart for explicit failure, bounded memory and no leaked workers.

See [local Keeper verification](../../../docs/records/foreground-keeper-local-2026-12-26.md) and the [capacity integration recheck](../../../docs/records/capacity-keeper-bridge-2026-12-26.md#integrated-pair). Keeper `55044af` passed the negotiated first-frame, rejection, replay and disabled controls. The parent repository still pins the old revision.

## 3. Verify the companion extension in its own project

- [ ] 3.1 Coordinate a separately scoped client change for both public entry points. Verify trusted-origin negotiation, memory-only pending records, fork isolation and no recovery secrets in persisted sessions or diagnostics.
- [x] 3.2 Implement same-parser retrieval for SSE and auto WS. Interrupt event 43 after 42 and test duplicate 42, gaps, mismatched IDs, redirects, keepalives and strict WS with zero HTTP fallback.
- [ ] 3.3 On a proven outer retry, claim pending state before history selection and rebuild from event zero. Verify one visible transcript, terminal and usage total, no partial tool execution and no duplicate committed tool effect under concurrent claims.
- [x] 3.4 Preserve one recovery owner per invocation. With a fake clock verify three extra attempts, 1/2/4 second waits plus one 0–500 ms sample each, no stacked retries and immediate interruption on cancel or deadline.
- [ ] 3.5 Expire pending state without scheduling a create. Verify the next eligible outer retry automatically creates a distinct generation using valid completed history or full input, while an unknown ID, authorization error or upstream failure cannot impersonate expiry.

## 4. Confirm end-to-end behavior and rollback

- [ ] 4.1 Run offline Pi plus `pi-retry` through Keeper and a synthetic bridge for SSE and auto WS. Verify +90 seconds yields one total upstream create and +301 seconds permits one replacement, including partial reasoning and tools. Compare disabled, old-client and strict WS controls.
- [x] 4.2 Record redacted integration results, verified host combinations and resource limits. Rehearse disabling new admissions and draining or cancelling retained work locally without recreating requests. Require separate production approval.
- [x] 4.3 Run Keeper race tests, companion extension regressions and `openspec validate --all --strict`. Record results and leave unsupported host acceptance open.

See [local integration and rollback](../../../docs/records/foreground-integration-2026-12-26.md). Same-invocation GET is not proof of a host retry relation. Cross-call claims remain disabled.
