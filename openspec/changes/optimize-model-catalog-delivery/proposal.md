## Why

A forced Pi refresh with the OpenAI API extension took 62.79 seconds in an isolated run and then displayed the same 486 cached rows. The gateway already supports validators and gzip on the versioned catalog, but the extension still requests a complete body and the front door can repeat expensive work before returning 304.

## What Changes

- Restore a compatible local model list before waiting for the network. Keep `pi --list-models --refresh` an explicit network validation, with bounded failure handling and an honest cached-result status.
- Reuse Pi's model store and HTTP `ETag` / `If-None-Match`. Avoid downloading, decoding and recompiling an unchanged catalog when the local projection is also current.
- Cache the final authorized versioned catalog at the gateway under strict resource bounds. Recheck access and the current source revision before reuse. Never substitute cached permissions or stale membership for an authoritative result.
- Use negotiated HTTP compression for changed bodies, with gzip and identity as the compatibility baseline. Verify conditional responses through the same delivery path.
- Show catalog source, age, validation outcome, encoding, sizes and stage timings in `/provider-info`. Compare normal listing, forced refresh and failure fallback with and without the extension.

## Capabilities

### New Capabilities

- `model-catalog-delivery`: Fast, permission-safe delivery and revalidation of the versioned Models API catalog, from the front gateway to the Pi extension.

### Modified Capabilities

None. Preserve the public plain list, catalog authority and ordering, sidecar resource limits, and diagnostic force-refresh contracts.

## Impact

This project owns front APISIX, the model-catalog publication boundary and integration verification. The companion `openai-api-pi-extension` needs separately scoped work for client caching and diagnostics. Reuse established HTTP and Pi facilities without a new cache service or Pi fork release.

The approved regression rollout covers Brotli negotiation on both versioned paths, root-alias gzip and the companion's compatible build scope and diagnostics. No inference routing changes, global timeout increases, new credential access or passive observation window. This change is independent of Responses history checkpoints and interrupted-generation recovery.
