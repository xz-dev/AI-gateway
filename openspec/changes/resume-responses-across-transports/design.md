## Context

[Responses path](../../../docs/responses-path.md) separates Keeper's completed history from its retained background streams. Today the WS bridge converts each turn to HTTP/SSE. That does not prove a WS-originated task survives a disconnect. In single-upstream mode a valid credential and a response ID may be enough to read an existing background task. That is not strict per-owner isolation.

The downstream Pi `a499f530` helper `packages/ai/src/api/openai-responses-background.ts` already resumes eligible explicit background SSE using a single parser and at most two GET reattachments. Extension `5d6e1c5` (`index.ts`, `replayOwnership`) delegates only explicit SSE to hosts advertising that capability. Internal SDK parser mode is not the user transport. Ordinary foreground SSE, automatic HTTP fallback, and WS are not automatically replayable. The local WS send-boundary candidates are evidence and building blocks, not a decision to suppress Pi retries forever.

## Goals / Non-Goals

**Goals:** Preserve one accepted generation across eligible drops, carry one identity model through all transport choices and isolate forks. Keep the running assistant stream open during recovery. Hand an unrecoverable network failure back to Pi.

**Non-goals:** No new WS protocol or transparent proxy replay, byte-offset upload resumption, blanket `background:true`, version/UA guessing, forced storage, changes to official Pi or production operations. Keep proxy heartbeats and the truncated-frame fix independent. Do not promise faster inference.

## Decisions

### Follow the Responses contract first

- [OpenAI WS mode](https://developers.openai.com/api/docs/guides/websocket-mode#reconnect-and-recover) and [client events](https://developers.openai.com/api/reference/resources/responses/websocket-events): `stream_id` is per-connection routing. `previous_response_id` links a new response to a prior one, including a fork. Neither subscribes a new socket to a running response. No documented WS attach command was found. Do not send a made-up `response.resume` or assume `background` works on WS.
- [Background mode](https://developers.openai.com/api/docs/guides/background) and [retrieve](https://developers.openai.com/api/reference/resources/responses/methods/retrieve): prefer `response.id` plus the last accepted `sequence_number` as `starting_after` on a streaming GET. The supported standard case starts with `background:true, stream:true` and compatible storage. Ignore non-stored keepalives. Do not use byte offsets, `Last-Event-ID` or a POST to simulate a resume.
- A request-local operation ID exists before dispatch. It stays stable across attempts to recover that generation, including a transport change. A separate attempt ID is for diagnostics. Bind the server's real response ID once known. Never equate these IDs or make an existing response ID the new generation's ID. Do not rely on `X-Client-Request-Id` as an idempotency or lookup contract; a pooled WS handshake cannot identify individual creates.

### Transport matrix

| User mode or transition | Before creation | During a generation | Next generation |
| --- | --- | --- | --- |
| Explicit SSE, including full history | HTTP POST only | Eligible SSE GET only | HTTP only; respect full-history choice |
| Auto WS to SSE | A proven unsent request or eligible rejection can use HTTP under existing policy | WS-originated retention must be proven; GET by current ID, never POST | HTTP while in cooldown |
| Auto SSE to WS | A later request may probe a fresh WS when cooldown ends | Keep the current SSE reader or reattach by GET; no mid-stream WS create | Probe once on real traffic, restore validated context only |
| WS to WS, including cached | Replace a dead socket before dispatch | No standard same-response WS attach; explicit WS stays strict | New socket, valid confirmed parent plus delta or full local history if available |

Explicit mode changes take effect at the next call boundary. If a caller requires strict WS, using HTTP retrieval would need a separate explicit choice. Do not promote an SSE-only session. An accepted task's identity survives a policy or transport switch; changing credentials or endpoint cannot move it. A caller-owned parent and server-only history must not be silently discarded. Never depend on retaining a lane cache after disconnection.

### One owner and one budget

Use the plugin bridge for plugin-owned WS/auto streams and the existing downstream host helper for supported explicit background SSE. Native Responses uses its own adapter, not the plugin. Converge their behavior, not their loops: delegate once via a proven capability; do not stack SDK, plugin and host reattachments. Decide separately whether to backport missing host support; this plan does not reopen the official-Pi extension backport. Preserve `stream` and `streamSimple` parity.

Use three additional recovery attempts per logical call, not per disconnect or transport. Wait 1/2/4 seconds plus bounded random jitter (proposed 0–500 ms), interruptible by cancellation or the remaining request deadline. Keep existing longer server-directed waits when applicable or return the error if they exceed the deadline. Disable nested provider retries for recovery requests. Distinguish these attempts from cooldown probes and Pi's ordinary generation retry budget. Report progress without emitting failed assistant turns during recovery. Exhausted network failures return once to Pi as network errors. Preserve structured delivery state, accepted output and tool effects so Pi can decide separately about a **new** generation. Do not disguise a network failure as a non-network string or restart from zero after output. Explicit cancellation, genuine 401/403, API errors and terminal responses are not reconnect signals. Preserve existing narrow explicit reference/connection-limit repairs.

### Retained tasks and fork safety

Keep endpoint, credential identity, current Pi session, branch/run generation and operation identity bound to one call. Pi `createBranchedSession` issues a fresh session ID; additionally guard same-session tree switches, concurrent summaries and background calls. Forks can share compatible, confirmed history, never live task IDs, cursors, sockets, timers or cancel handles. Do not resolve a session's 'latest response'. Revoke the old reader on handoff, fence late events, and advance the cursor only after the existing parser accepts a whole event. Preserve partial tool assembly without executing tools twice.

Before expanding retention, require server-side authorization for lookup, stream and cancel, including same-key siblings. Evaluate per-operation unguessable scoped capability or equivalent authenticated ownership. Client-supplied session IDs alone are not authorization. Bound orphan lifetime, disk, memory and concurrency; preserve explicit cancellation, storage vetoes and retention policies. Disconnect and deliberate abort must not become equivalent. No payloads, credentials, raw task IDs or cursors in shared logs.

Pre-ID recovery is a separate feasibility gate. Only an authenticated atomic reservation/lookup bound to a single operation could distinguish pending upload, accepted, running, terminal and definitively not admitted. Test late delivery and races with registration, expiration and restart. An empty lookup is not proof of non-execution. Without that guarantee, return a network error to Pi. Do not invent a public header or endpoint in this slice.

### Runtime comparisons

- [Codex client](https://github.com/openai/codex/blob/c38deaad741577294d6fc4769532ec6c3d07dc79/codex-rs/core/src/client.rs#L957-L985) and [fallback tests](https://github.com/openai/codex/blob/c38deaad741577294d6fc4769532ec6c3d07dc79/codex-rs/core/tests/suite/websocket_fallback.rs#L294-L355): temporary HTTP fallback can probe WS on a later turn; 426 is treated separately. Adopt later-turn probing, not a claim that a transport switch resumes model output. [Retry loop](https://github.com/openai/codex/blob/c38deaad741577294d6fc4769532ec6c3d07dc79/codex-rs/core/src/responses_retry.rs#L181-L237) can retry the request and hide the first fast error. Do not copy resubmission as reattachment.
- [OpenCode pool](https://github.com/anomalyco/opencode/blob/e654298e91eaaa9c7f85722807dbd5a3b9f2ac2d/packages/ai/src/route/transport/websocket-pool.ts#L325-L450) and [session tests](https://github.com/anomalyco/opencode/blob/e654298e91eaaa9c7f85722807dbd5a3b9f2ac2d/packages/ai/test/websocket-pool-session.test.ts#L178-L302): partition by session and handshake affinity, distinguish not-sent, ambiguous and accepted delivery. Do not replace Pi's temporary cooldown with sticky HTTP.
- [OpenAI Agents Python](https://github.com/openai/openai-agents-python/blob/46167fb392dda864984e2097f4157a9cef588588/src/agents/models/openai_responses.py#L1607-L1716): send entry is a conservative uncertainty boundary; a pre-event failure alone is not proof of non-delivery. Keep unsafe replay decisions outside transparent recovery.
- [Vercel AI SDK](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-resume-streams): a retained application stream can be rejoined with GET. This is UI stream recovery, not a provider resume guarantee. Do not copy chat-wide latest-stream lookup or its abort limitations.

## Risks / Trade-offs

- Foreground retention changes privacy, cancellation, cost and capacity. Keep it disabled until separately approved and tested. Reuse Keeper only if it can own the live upstream lifecycle and durable event ordering. A cached conversation alone is insufficient.
- Losing the connection before the first event can leave no usable server ID. No automatic response lookup by shared parent or payload hash. Report unresolved delivery separately from a failed generation.
- Older clients may retry on text alone. Measure actual create/POST counts across the external Pi handoff as well as within the recovery owner. Do not claim exactly-once execution for arbitrary hosts or unknown upstream failures.

## Migration Plan

Validate existing background SSE first on synthetic loopback. Add authenticated retention behind an explicit capability only after the ownership, cancellation and resource gates. Then validate auto WS-origin recovery and later WS probing; evaluate pre-ID lookup last. Keep legacy paths when capability is absent. Roll back by disabling new admission, draining or expiring retained work and reverting the client policy without rerunning creates. Publication, installation and live activation require separate review.
