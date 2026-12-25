# Repeated Codex first-output timeouts and WS disconnects — 2026-12-24

Times below are UTC+8. Read-only observations, not a load test. See [native guard rollout](sub2api-first-output-2026-12-23.md) and [tunnel transport](cloudflared-auto-2026-12-24.md).

## Separate the two clocks

At 08:38:37 and 08:38:53, Sub2API reported `first_output_timeout`, `phase=response_headers`, medium Astra, after 120 seconds each. The attempts started about 16 seconds apart. AISIX and CPA logged 499 near cancellation. These are not three independent failures. Later requests matching the two body sizes completed with recorded first-token times of 103.7 and 108.8 seconds. Matching byte counts suggest repeats, not identity.

08:20–08:45, same Sub2API account and model, streaming medium usage rows with `first_token_ms`, grouped by input plus cache-read tokens:

| Tokens | Rows | Median (lower rank), seconds | Maximum, seconds | ≥90 s |
|---|---:|---:|---:|---:|
| <100k | 77 | 9.2 | 27.8 | 0 |
| 100k–<300k | 10 | 30.8 | 48.7 | 0 |
| ≥300k | 39 | 69.4 | 118.1 | 7 |

This sample excludes missing usage/TTFT. It measures association, not failure rates. A turn with TTFT 118.1 s finished in 122.5 s: the guard is not a total-duration cap. CPA logs truncate session identifiers; credential affinity hits are not prompt cache hits.

09:00–09:15:40: 83 AISIX Astra HTTP 200s and 16 cancellations near 120 s across seven distinct body sizes (2.46–2.66 MB). One size repeated four times. HTTP 200 alone does not prove terminal success. Across 09:00–09:42, 41 guard events and 39 completed Sub2API HTTP 504 log entries. The two unmatched guard events at 09:10:19 and 09:10:29 fit the start times of two Keeper turns that ended early at 09:09:40, within 1.4 s after allowing for the guard. Possible continued upstream work after disconnect; no shared ID proved the join.

At 09:34:29 five active turns ended with client-side EOF within 46 ms despite different frame ages. No matching connector re-registration. Investigate shared client/proxy/edge paths separately. [RFC 6455 §7.1.5](https://www.rfc-editor.org/rfc/rfc6455#section-7.1.5) defines 1006 locally when no Close frame was received. Neither Keeper EOF nor APISIX 101 proves a particular client observed 1006.

## What to check next

- Match client attempt time, anonymized session and request identifiers, route, effort, first event, abort reason and terminal status. Compare within context-size bands and normalize disconnects by time spent waiting. Never collect prompts or credentials. Distinguish post-error socket disposal from an interrupted active turn.
- Compare a compacted session with a long one on the same route during normal use. [OpenAI latency](https://developers.openai.com/api/docs/guides/latency-optimization) separates first output from completion. [Caching](https://developers.openai.com/api/docs/guides/prompt-caching) can help but does not guarantee low latency. Reports include [slow cached turns](https://github.com/openai/codex/issues/53640), [zero events](https://github.com/openai/codex/issues/32987) and [explicit 429 backoff](https://github.com/openai/codex/issues/63861); none identifies this provider-side cause.
- Compare provider headers, first event and downstream headers before blaming the provider. [CPA #4280](https://github.com/router-for-me/CLIProxyAPI/issues/4280) and [optional buffering](https://github.com/router-for-me/CLIProxyAPI/pull/5115) explain why these can differ. Verify effective settings. Heartbeats do not supply semantic output.
- Before increasing the guard, measure late successes versus longer stalls. Verify cancellation propagation before adding retries. Keep one retry owner; never replay visible output or tool effects. No production setting changed for this investigation.
