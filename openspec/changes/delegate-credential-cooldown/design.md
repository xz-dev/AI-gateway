## Context

A pooled model identifies many credentials. A gateway timeout can follow a client cancellation even when no provider credential failed. AISIX previously excluded the preferred target when a second, stale target appeared healthy. Sub2API separately blocked the pooled account/model after repeated transient errors.

## Goals / Non-Goals

Keep AISIX failure handling inside the current request. Preserve credential rotation, caller authorization, quota, account blocks, health probes and existing retry budgets. Do not deploy the CPA first-chunk experiment or patch Sub2API.

## Decisions

Require exactly `cooldown: {enabled: false}` for all direct rows, including glob and wildcard. Refuse missing or ambiguous values rather than relying on image defaults. Keep bounded fallback, native ordering and consistent hashing. The two retired GPT alternatives are the only membership changes; each retained route has one Codex target and zero fallbacks.

Use the existing Sub2API environment settings `GATEWAY_OPENAI_FIRST_OUTPUT_TIMEOUT_SECONDS=300` and `GATEWAY_OPENAI_HIGH_EFFORT_FIRST_OUTPUT_TIMEOUT_SECONDS=360` on the deployed image. These bound the wait for semantic output, including headers, for native streaming OpenAI Responses across providers. They do not set the total generation time or rotate CPA credentials. Leave the distinct stream-timeout penalty and account/model cooldown settings unchanged.

The initial 120/240-second values cut off slow but valid turns. For the follow-up, first raise AISIX `upstream.stream_timeout_ms` to `360000` in a separate approved window. Back up both private copies, preserve the bind mount and verify the mounted value, listeners and unchanged models. Then apply the Sub2API environment change. AISIX bounds stream startup and gaps, not the same clock as semantic output. A client or proxy may still abandon a turn first, especially at equal deadlines. Compare delivered terminal events as well as server usage.

## Risks / Trade-offs

Repeated requests can revisit a dead target. Monitor per-target failures; remove retired targets rather than caching evidence about an entire pool. Test overload followed by success with a second target still available. A policy reset does not resolve provider stalls.

Preview against a fresh baseline and require renewed approval of the expanded diff, interrupted streams and rollback. Verify Admin access first. Restore the protected previous resources on failed readback. Roll out the two Sub2API environment changes separately, checking the same image, effective environment, readiness and untouched neighbors. Roll back through the guarded snapshot with a fresh preview and approval. Long silent but valid requests can hit the new limit.
