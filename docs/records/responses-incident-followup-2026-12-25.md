# Responses incident follow-up — 2026-12-25

Scope: close the historical investigations by evidence review, **not** by declaring all symptoms fixed. See [rollout](responses-keepalive-production-2026-12-25.md) and [previous evidence](codex-first-output-research-2026-12-24.md). No production test inference. Times below are UTC unless marked otherwise.

## #1 — 502, 503 and WS 1000 are different signals

Bounded Docker log sample 04:18–04:42, after proxy `a008729` started at 04:16:54. Up to 25,000 lines per service; no service hit the cap. Status markers are per-hop observations, not client error counts. The proxy had 7 status 101 records; Keeper had 36 status 200 records. Neither showed 502/503/504. An upgrade or 200 does not prove terminal delivery.

**One 502 remains visible** at 04:30:26: Sub2API recorded a Chat Completions POST (~8.82 s), AISIX recorded a Responses POST (~8.81 s). Timing is consistent with two views of one failure, not proof. Do not count them twice or attribute them to the keepalive change. A WS 1000 is normal at the protocol level but can still precede model completion. Check the application terminal and whether the turn was active, not the close number alone. Historical client reports have no unique matching record.

## #24 — historical 503

No matching 503 status in this window at the proxy, Keeper, Sub2API or AISIX. The route no longer cools a pooled model across requests; request-local fallback stays bounded. Local replay verified fallback on 503 with Retry-After and a fresh primary on the next request. This addresses persistent suppression, not every upstream outage, admission refusal or account limit. A third simultaneous compressed upload can also get a deliberate proxy 503. On recurrence, identify the first hop returning 503 and compare decoder occupancy, account capacity and target status before changing routing.

## #47 — overlapping attempts and cost

A previous disconnect after a tool event followed by a different response ID was a new turn, not a cursor resume. Overlapping lifetimes and duplicate billing were not established. Keeper's 36 records include 13 with a previous parent and 23 without. Those counters cannot prove overlap, deduplication or charging. `previous_response_id` supplies history, not an active execution handle. The deployed proxy forwards once; plugin `3902398` bounds recovery per invocation, not across a new outer agent invocation. After uncertain delivery with no visible output, fresh inference can still incur cost. Once output exists, never regenerate; only resume a retained response. Compare pseudonymous invocation and response IDs, create/GET counts, first output, cancellation, end and usage timestamps if this recurs. Verify the actual client version first.

## New occurrence — amoeba, 04:51:50 UTC (12:51:50 UTC+8)

Separate 04:51:35–04:52:05 UTC sample. The local Responses assistant error at 04:51:50.625 contained `request_timeout` and `stream closed before response.completed` at sequence 3. It had a response ID and an empty thinking block. A later assistant result at 04:52:07.435 stopped normally with a different ID. Not cursor recovery. The initiator of the second attempt and charges are unknown.

Sub2API logged three upstream stream failures at 04:51:50.108–.434 despite outer status 200. AISIX logged three corresponding error signatures with 502 and ~10–16 s durations. Keeper recorded three `request_timeout` 502s; three client-side session EOFs followed. Do not add hop counts. No unique trace identifies one of the three as the local request. This looks like a shared upstream interruption, not the 300/360 s first-output guard or evidence that the 25 s heartbeat failed. An explicit error frame is terminal, not permission to regenerate. On recurrence check the upstream executor and egress around this time before changing gateway timers.

## New occurrence — plugin session, 06:52:07 UTC (14:52:07 UTC+8)

The assistant had a response ID, thinking and nonempty text when `stream_read_error: unexpected EOF` reached the client at 06:52:07.056. In the same short window AISIX logged upstream EOF at 06:52:06.675 (502), Sub2API at .793 (outer 200), and Keeper logged `stream_read_error` at .804 (502). A proxy socket closed at 06:52:07.158 after eight application heartbeats and 17/18 Pongs over its lifetime. A second, much longer upstream request also failed nearby. Timing supports an upstream interruption, not attribution to a missed Pong or proof of the first failing leg.

The separate `pi-retry` extension added its retry marker. Its `classifyError` path can opt an otherwise non-retryable error into retry without checking output content. A new assistant call started at 06:52:09.652 and later returned `toolUse` with a different response ID. This is not same-response recovery. Check the outer retry owner and output-state protection on recurrence. No duplicate tool execution or billing has been established.

## #48 — 1006 and silent disconnects

Seven proxy close records had 33 Pings, 33 Pongs, zero missed and one application keepalive. Six opens in this interval need not pair with seven closes across the window boundary. Keeper logged seven client-side session EOFs (`close_code=-1`), no active-turn close markers or invalid UTF-8 markers. A client-side EOF at Keeper describes the adjacent leg, not the original client or the first failing hop. No tunnel re-registration was observed in the sampled container logs; an empty log is not proof of path health. Earlier 1006s near QUIC closes remain correlational.

The deployment covers stalled active turns and truncated-message handling. This short sample shows the heartbeat being sent and no observed repeat of the UTF-8 signature, not elimination of 1006. On recurrence, collect a short time window with timezone, route (public Cloudflare vs Tailnet), active vs idle, first/last event times, matched per-leg pseudonyms and close initiator. Distinguish EOF before output, incomplete tool state and post-terminal cleanup. No prompts, secrets or raw logs in records. No continuous monitoring.
