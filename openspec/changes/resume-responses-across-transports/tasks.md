## 1. Establish the transport and identity baseline

- [ ] 1.1 Compare the deployed Keeper and Bridge with their maintained revisions, including disconnect, stream spool, cancel and retention paths. Record a capability matrix for explicit SSE, foreground SSE, auto fallback SSE and WS rather than inferring support from a response ID.
- [ ] 1.2 Use loopback faults to record old and candidate behavior for pre-send loss, partial upload, accepted before first event, partial text/tool output and successful terminal delivery. Count handshakes, WS creates, HTTP POSTs, GET cursors, upstream generations and tool executions separately.
- [ ] 1.3 Verify the retry owner at both plugin entry points, native Responses and the AgentSession boundary. Demonstrate that the older candidate's permanent retry veto and text workaround are not the final network-error policy. Document host capability differences and resolve the fork fixture integration conflict in a validation mirror.

## 2. Prove standard HTTP recovery first

- [ ] 2.1 Reuse the existing downstream explicit background SSE reader. Demonstrate one initial POST, event 42 accepted, interrupted 43, GET after 42 and a single terminal result. Verify SSE-only full-context mode never opens WS, including during retries.
- [ ] 2.2 Coordinate one owner and one three-attempt budget across reattachments. Verify 1/2/4-second waits plus bounded jitter using a controlled clock, including failure to open a GET, repeated stream loss, cancellation during sleep and deadline expiry.
- [ ] 2.3 Confirm no duplicate text, tool arguments, completions, callbacks or usage after replay. Test duplicate sequences, sequence gaps, changed IDs, keepalives, terminal events, real errors and unavailable retention. Verify only one final network error reaches Pi on exhausted transport recovery.

## 3. Gate Keeper retention and fork safety

- [ ] 3.1 Review operation ownership, opt-in retention, TTL, byte/concurrency quotas, restart behavior and cancellation semantics before any foreground expansion. Record approval or keep the capability disabled. Demonstrate that unrelated API keys and same-key sibling operations cannot read or cancel each other's tasks.
- [ ] 3.2 After approval, make eligible foreground SSE and WS-originated generations retrievable through the standard GET shape. Verify disconnect does not restart inference, explicit cancellation stops work, expiration frees resources and unsupported endpoints retain their existing behavior.
- [ ] 3.3 Test forks sharing a confirmed parent and identical input, concurrent calls in one session, branch switches, stale callbacks, changed endpoint and rotated credentials. Assert independent IDs, cursors and cancellation, no cross-delivery, and no secret or body logging.

## 4. Exercise both directions of transport change

- [ ] 4.1 Verify auto WS to SSE for a failed upgrade before dispatch (one POST) versus an interrupted retained generation (GET only). Check explicit WS never silently downgrades and real auth failures never trigger fallback.
- [ ] 4.2 Verify auto SSE to WS only probes on a later real turn after cooldown. Require one probe, no synthetic create, no interruption to the SSE reader, and a validated parent plus delta or complete local history. Confirm server-dependent history fails closed if unavailable.
- [ ] 4.3 Verify stale-socket replacement before dispatch, WS-only and cached modes, a fresh operation per generation, and stable operation and response IDs on reattachment. Exercise both the extension and native adapter without stacking retries.

## 5. Investigate the no-ID window and prepare handoff

- [ ] 5.1 Evaluate an authenticated, atomic pre-dispatch reservation and lookup against standards and Keeper capabilities. Demonstrate delayed admission, ambiguous lookup, expiry and concurrent delivery cannot create two generations. Document a separate approval gate if a nonstandard protocol is necessary.
- [ ] 5.2 Test unsupported or missing-ID recovery and the final Pi policy with a real isolated agent session. Distinguish a new generation from reattachment, including after partial tool calls. Record unsupported clients and any remaining duplicate-execution exposure.
- [ ] 5.3 Validate the OpenSpec change and the full suite with strict validation, obtain independent review and record reproducible local results. Keep user acceptance, CI, publication, installation and any approved production rollout separate.
