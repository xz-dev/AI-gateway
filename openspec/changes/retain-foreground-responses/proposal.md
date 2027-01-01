## Why

A network switch can outlast three transport retries even though the model is still generating. A completed history checkpoint cannot resume that live response, and a later agent retry can otherwise pay for a second generation or repeat a tool effect.

## What Changes

- Opt eligible foreground Responses streams into a 300-second disconnect grace period at Keeper, starting only after a valid response identity is available. Preserve the caller's foreground and storage choices.
- Allow an explicit SSE or auto-mode client to retrieve the same generation over HTTP. Keep strict WS on WS and leave explicit background replay unchanged.
- Keep pending client state in process memory only. Reuse the current parser within a call; reconstruct it without repeating visible output, tools or usage on a proven retry of the same logical operation.
- Retain the three recovery attempts per plugin invocation and the existing outer Pi retry policy. After expiration, allow the next eligible outer retry to start fresh automatically. Never treat intentional cancellation or an upstream terminal failure as a disconnect.
- Require operation-scoped authorization, bounded retention, isolation tests and a safe capability-off path. No pre-ID admission protocol or durable restart recovery.

## Capabilities

### New Capabilities

- `foreground-response-retention`: Detach and reclaim an authorized foreground response across client connections and agent retry invocations, with bounded lifetime and safe expiry.

### Modified Capabilities

None. This specializes the pending `resume-responses-across-transports` plan; it does not change relay keepalive, Sub2API retry policy or completed-history semantics.

## Impact

Keeper owns the active generation, retained events and cleanup. The independent OpenAI API extension needs a compatible client change and a verified host retry identity. The bridge must preserve the original upstream leg. No new database, private WS message, Pi fork release or change to `pi-retry` is assumed. Retention increases resource use and can incur provider costs while the client is offline. Production enablement requires separate approval.
