# Responses WS deadline before the first event — 2026-12-26

Reported text:

```text
Error: Responses WS deadline reached before first event; outcome unknown. Check before resubmitting.

[pi-retry] provider returned error
```

**The client started a send but did not accept a first application event before its deadline.** That is not a failed handshake, a server `request_timeout` event, or a loss after partial output. It does not prove whether an upstream accepted, executed or billed the request. The second line is the retry extension's classification, not another server error and not proof that a retry ran.

## Local reproduction

Used isolated copies of the installed companion `6e95dcb` and candidate `7014e65` with fork `a499f530ec`, `pi-retry` `3e50473`, Node 26.15.1 and a synthetic loopback WS server. No user session, production lookup, real credential or inference. The short **350 ms** test timeout is not a measurement of the incident.

Reproduce with the setup in [the real scheduler control](foreground-retry-identity.md#actual-outer-calls-after-a-ws-interruption--2026-12-26). In a temporary copy of `ci/foreground-outer-retry.mjs`, set `timeoutMs: 350` alongside `maxRetries: 0`. On the first provider invocation accept each `response.create` and send no application event. For the slow close control, pause reading on that server socket immediately after accepting the create (`ws.pause()`). For the prompt close control, keep reading so `ws` answers the client close. Complete the second invocation normally. Keep one outer retry, use a clean home per run and count only synthetic operations. Do not log message bodies or headers.

Both revisions gave these results:

| First invocation | Exact deadline text | Marker | Scheduled retries | Provider calls | Accepted WS creates | Completions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Slow close, no retry extension | 1 | 0 | 0 | 1 | 1 | 0 |
| Slow close, retry extension | 1 | 1 | 1 | 2 | 2 | 1 |
| Slow close, cancel scheduled wait | 1 | 1 | 1 | 1 | 1 | 0 |
| Prompt close reply, retry extension | 0 | 0 | 1 | 2 | 5 | 1 |

All HTTP GET, POST and tool execution counts were zero. In the last row the plugin sent four creates in one invocation, then the host invoked it again. The final error on the first invocation was network recovery exhaustion, **not** the reported text. Do not attribute five creates to this incident.

Direct `streamSimple` controls without a scheduler reproduced the exact text on each of three delayed or withheld close replies per version. With immediate replies, each version made four creates even when the server sent only WS Pings and observed Pongs. One JSON `keepalive` or `response.created` changed the error to **after** first event, with one create. Neither is proof of model output. A complete response succeeded and caller cancellation returned `aborted`, each with one create.

## Why the result changes

- `src/responses-websocket-fetch.ts` marks `sendStarted` at the socket send boundary, not on provider acceptance. `firstMessage` waits for an SDK message. Ping/Pong control frames do not satisfy it. `nextItem` arms an idle timer per iterator wait using `options.timeoutMs`.
- The OpenAI SDK also arms its fetch timeout before it calls the bridge. The bridge awaits the first WS message before resolving fetch. An SDK abort closes the socket locally with code 1000. This deadline can therefore expire before the per-item timer. In the tested host, explicit options and provider timeout settings precede the HTTP idle default of 300,000 ms. Actual incident settings and elapsed time are unknown.
- In `6e95dcb` see `src/responses-websocket-fetch.ts:409–452,999–1000,1049–1054,1151–1154`; in `7014e65` see `:438–482,1095–1096,1145–1150,1251–1254`. A fast close reply can reach `markNetworkFailure` as a close code **before** the bridge classifies the already-aborted request as a deadline. `src/network-recovery.ts` treats 1000 as transient but excludes the explicit idle timeout. `src/recovery-stream.ts` can therefore spend the no-output recovery budget for a locally expired request. The prompt-close trials recorded both `provider_ws_execution_unknown` (`before_first_event`, `deadline=true`, code 1000) and `provider_network_recovery_exhausted`. With a slow reply, the idle timeout won instead.
- `pi-retry/src/retry.ts:120–144` can append the marker to an otherwise non-retryable provider error. The scheduler may then start a fresh invocation. The cancel control distinguishes scheduling from dispatch.

## Local fix and recheck

Companion `ed41b04509331cdcb729c0dca69f1872d48ba1b6` now checks the SDK request signal before recording a first-event failure as transient. A close acknowledged after local expiry cannot spend the plugin's network retry budget. Peer-initiated code 1000 with a live request is still eligible. No timeouts, Pi code or outer scheduling policy changed.

The focused regression failed before the fix on the immediate `1000: aborted` acknowledgement. The SDK-first, delayed acknowledgement and genuine peer-close controls now pass. The five transport/recovery suites passed 222/222 on rerun. An initial concurrent run failed one stock SSE overloaded-after-text assertion, outside the changed WS path. Its file passed 76/76 alone. The source of that transient failure was not established.

The same 350 ms loopback experiment on stock 1.10.0 and fork `a499f530ec` saw **one** create per provider invocation for both close timings and for Ping/Pong-only traffic. With one allowed outer retry, both timings now produced the original deadline text, one marker, two provider calls, two creates and one completion. Cancelling the wait or omitting `pi-retry` kept the count at one. There were no HTTP calls or tool executions. This is a local fix, not proof of deployment or of why the upstream stayed silent.

The missing first event in the reported session remains unexplained. Correlation needs approximate time and timezone, ingress, elapsed wait and redacted transport/phase, deadline, close code and retry counts. Check for an already-running or completed attempt before manual resubmission. Do not include bodies, keys, operation proofs or private session data.
