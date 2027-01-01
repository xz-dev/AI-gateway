## Evidence review — 2026-12-25

[Plugin `004e107`](https://github.com/xz-dev/openai-api-pi-extension/commit/004e107) shipped the stock-host background reader after separate approval. Native-capable hosts still own their parser. In a synthetic explicit-SSE check against the downstream helper, each of `stream` and `streamSimple` sent one POST, accepted sequences 0–42, lost a partial 43, then made one GET with `starting_after=42`. Replaying 42 then 43 gave 44 ordered callbacks, one completion, five total tokens and zero WS upgrades. See `tests/network-recovery.test.ts` and `tests/response-replay-ownership.test.ts` at that revision for the clock, fault, fragmented tool, cancellation, concurrency and outer retry cases. The downstream candidate's `openai-responses-background-replay.test.ts` also checks failed GET opens and shared waits. The stock locked suite passed 840 with seven capability skips; targeted checks passed 91 per host. These are not a release of the Pi fork.

## 1. Establish the transport and identity baseline

- [ ] 1.1 Compare the deployed Keeper and Bridge with their maintained revisions, including disconnect, stream spool, cancel and retention paths. Record a capability matrix for explicit SSE, foreground SSE, auto fallback SSE and WS rather than inferring support from a response ID.
- [ ] 1.2 Use loopback faults to record old and candidate behavior for pre-send loss, partial upload, accepted before first event, partial text/tool output and successful terminal delivery. Count handshakes, WS creates, HTTP POSTs, GET cursors, upstream generations and tool executions separately.
- [ ] 1.3 Verify the retry owner at both plugin entry points, native Responses and the AgentSession boundary. Demonstrate that the older candidate's permanent retry veto and text workaround are not the final network-error policy. Document host capability differences and resolve the fork fixture integration conflict in a validation mirror.

## 2. Prove standard HTTP recovery first

- [x] 2.1 Reuse the existing downstream explicit background SSE reader. Demonstrate one initial POST, event 42 accepted, interrupted 43, GET after 42 and a single terminal result. Verify SSE-only full-context mode never opens WS, including during retries.
- [x] 2.2 Coordinate one owner and one three-attempt budget across reattachments. Verify 1/2/4-second waits plus bounded jitter using a controlled clock, including failure to open a GET, repeated stream loss, cancellation during sleep and deadline expiry.
- [x] 2.3 Confirm no duplicate text, tool arguments, completions, callbacks or usage after replay. Test duplicate sequences, sequence gaps, changed IDs, keepalives, terminal events, real errors and unavailable retention. Verify only one final network error reaches Pi on exhausted transport recovery.

## 3. Gate Keeper retention and fork safety

- [x] 3.1 Review operation ownership, opt-in retention, TTL, byte/concurrency quotas, restart behavior and cancellation semantics before any foreground expansion. Record approval or keep the capability disabled. Demonstrate that unrelated API keys and same-key sibling operations cannot read or cancel each other's tasks.
- [ ] 3.2 After approval, make eligible foreground SSE and WS-originated generations retrievable through the standard GET shape. Verify disconnect does not restart inference, explicit cancellation stops work, expiration frees resources and unsupported endpoints retain their existing behavior.
- [ ] 3.3 Test forks sharing a confirmed parent and identical input, concurrent calls in one session, branch switches, stale callbacks, changed endpoint and rotated credentials. Assert independent IDs, cursors and cancellation, no cross-delivery, and no secret or body logging.

## 4. Exercise both directions of transport change

- [x] 4.1 Verify auto WS to SSE for a failed upgrade before dispatch (one POST) versus an interrupted retained generation (GET only). Check explicit WS never silently downgrades and real auth failures never trigger fallback.
- [x] 4.2 Verify auto SSE to WS only probes on a later real turn after cooldown. Require one probe, no synthetic create, no interruption to the SSE reader, and a validated parent plus delta or complete local history. Confirm server-dependent history fails closed if unavailable.
- [ ] 4.3 Verify stale-socket replacement before dispatch, WS-only and cached modes, a fresh operation per generation, and stable operation and response IDs on reattachment. Exercise both the extension and native adapter without stacking retries.

## 5. Investigate the no-ID window and prepare handoff

- [ ] 5.1 Evaluate an authenticated, atomic pre-dispatch reservation and lookup against standards and Keeper capabilities. Demonstrate delayed admission, ambiguous lookup, expiry and concurrent delivery cannot create two generations. Document a separate approval gate if a nonstandard protocol is necessary.
- [x] 5.2 Test unsupported or missing-ID recovery and the final Pi policy with a real isolated agent session. Distinguish a new generation from reattachment, including after partial tool calls. Record unsupported clients and any remaining duplicate-execution exposure.
- [ ] 5.3 Validate the OpenSpec change and the full suite with strict validation, obtain independent review and record reproducible local results. Keep user acceptance, CI, publication, installation and any approved production rollout separate.

## Remaining scope

- **1.1–1.3 — partial.** Protocol comparison, transport counters and isolated AgentSession tests exist. The full revision comparison and upload/admission matrix are not established. The latest Pi patch replay stopped at the transport indicator conflict; do not claim integrated ownership on that baseline.
- **3.1 verified locally; 3.2–3.3 remain open.** Keeper `b251c57` checks operation binding, restart, quotas, expiry and cancellation. Leave admission disabled by default. The separate foreground candidate demonstrated recovery inside a call, not approval for wider enablement or cross-call ownership. See the [local controls](../../../docs/records/foreground-integration-2026-12-26.md) and [retry identity gate](../../../docs/records/foreground-retry-identity.md).
- **4.1 verified locally; 4.3 partial.** The companion's 426, 401/403, strict WS and retained auto-WS controls distinguish an unsent create from a GET after dispatch. Native-adapter parity and operation identity across socket replacement remain open. For 4.2 see the one-probe, cooldown and server-dependent ancestry cases in `tests/websocket-transport.test.ts` and `tests/durable-provider.test.ts`.
- **5.1 — design only.** No authenticated atomic pre-ID reservation or concurrency proof. **5.3 — partial.** Plugin CI and independent review are not end-to-end approval of the broader change.
- **5.2 local host policy.** The [real scheduler and companion probe](../../../docs/records/foreground-retry-identity.md) used strict WS without retention. With a partial tool call and `pi-retry`, both hosts sent two creates, no GET and executed zero tools. Without the extension or after cancelling its wait there was one create. Before the first ID the synthetic origin accepted five creates across two provider calls. This is not evidence of live charges, a cross-call claim, or another host's behavior.
