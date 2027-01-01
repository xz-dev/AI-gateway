## Context

See [proposal.md](proposal.md). Isolated CLI samples from the same investigation:

| Loaded extensions | Command | Elapsed | Result |
| --- | --- | ---: | --- |
| None | `pi --list-models --refresh` | 0.46 s | exit 0 |
| OpenAI API extension only | `pi --list-models` | 4.08 s | 486 extension rows |
| OpenAI API extension only | `pi --list-models --refresh` | 62.79 s | exit 1, timeout, 486 cached rows |
| Default set | `pi --list-models` | 8.09 s | 486 extension rows |
| Default set | `pi --list-models --refresh` | 82 s cutoff | external timeout, not a completed measurement |

These samples show a blocking refresh, not the cause of the delay. They include startup and temporary sandbox overhead. They do not establish response encoding, the first failing hop or time spent compiling metadata. Pi waits for all loaded providers on explicit refresh. Its ordinary listing can use the local store. The extension at `004e107` restores stored entries, but `fetchCatalog` sends no validator and rejects non-2xx responses before parsing. A 304 needs its own success path.

The [gzip rollout record](../../../docs/records/front-catalog-gzip-2026-12-21.md) measured 4,699,516 identity bytes versus 889,410 gzip bytes. It also recorded slow transfers after compression. `services/firewall/apisix/lua/model_list_intersection.lua` obtains current Sub2API entitlements, fetches the versioned catalog, filters it and only then checks the final ETag. The front has a shared admission slot. `services/routing/model-catalog/src/service.ts` already serves a current published projection while refreshing aged metadata. A new authority generation can require a new projection.

## Goals / Non-Goals

**Goals:** Remove network dependency from warm ordinary listing. Avoid body transfer and local compilation on an unchanged forced refresh. Reduce repeated gateway work without weakening authorization. Make delay and fallback observable.

**Non-Goals:** Do not change provider membership, public error shaping, inference traffic, the plain list, `/models-table/refresh`, CLI exit semantics, or global retry and timeout settings. No custom compression format, catalog diff protocol, new cache service or production observation window.

## Decisions

### 1. Restore Pi's local projection independently of HTTP validation

Use the existing `ModelsStore` and generation-checked `RefreshModelsContext.publish` instead of maintaining another model database. Both inspected hosts expose `models`, `checkedAt` and `etag`. The fork also exposes `source`; do not assume stock Pi persists that optional field. Follow the host's `remote-catalog-provider.ts` conditional request pattern, not its public-catalog trust assumptions.

Bind the saved projection and validator to provider, effective endpoint and route, exact wire `client_version` (use `X.Y.Z` for `X.Y.Z-xz.<number>.<number>.g<hex>` builds only), credential/account scope, representation selection and local projection inputs. Include local metadata rules, data versions and adapter schema. Use a non-secret scope identifier, never a raw key or proxy URL with user information. On hosts without persisted scope support, use a small private compatibility receipt bound to the published entry and validator, not a second copy of the catalog. A missing, torn or mismatched binding cannot authorize reuse. If a host cannot establish this binding, use an unconditional load rather than mixing scopes. Do not edit Pi's store file outside its API.

- **Warm ordinary startup/list:** restore a compatible validated local projection before network work. Offline initialization never fetches. Let the host schedule background validation when permitted. A short-lived listing must not depend on a detached job surviving process exit.
- **Explicit `--refresh`:** bypass freshness shortcuts, not validators. Send a real request. Bound the extension's warm validation inside the host deadline, including body read and local processing. Use the existing 15-second catalog connection budget as the initial warm ceiling or the shorter caller deadline. Do not add a retry loop. Keep cold loads under the caller's existing deadline. Measure the extension separately from the all-provider CLI barrier.
- **Failure:** keep the last compatible projection on transient failure within the existing eligibility policy. Mark it cached, do not advance `checkedAt`, and propagate the refresh failure. Never use an old list to indicate current authorization. A denial, logout, known credential change or invalid scope blocks that snapshot and validator. Honor existing opaque authorization error handling. No cold failure becomes an empty successful catalog.

`private, no-cache` requires HTTP revalidation. The local Pi model list is a previously imported application snapshot, not an HTTP response that the gateway may serve as fresh. Do not add shared CDN caching or advertise stale success on behalf of an authenticated user.

### 2. Validate the exact representation and publish atomically

Send the stored ETag verbatim in `If-None-Match` only when the corresponding local projection is usable. Handle 304 before `response.ok` or JSON parsing. Keep the projection and update its successful check time. Do not compile a 304 or parse a nonexistent body. If local settings or bundled metadata changed, request a full body for recompilation even when remote bytes did not change. An unexpected 304 without usable state is a protocol failure, not an empty catalog or an unbounded retry.

For 200, validate complete transfer, decoding, catalog shape and local enrichment before publishing models, validator and timestamp together. A valid 200 without an ETag clears the prior validator. Discard aborted or superseded publications. Coalesce equivalent in-flight refreshes within one scope, without letting a cancelled waiter cancel unrelated readers. A forced call cannot be satisfied by an offline-only operation.

### 3. Cache the filtered versioned catalog only behind fresh authorization

Keep the admission bound and the existing sequence: validate the current key and derive the exact allowed IDs from Sub2API first. Do not cache this decision. A non-success, malformed entitlement result or unavailable authority never hits a final body or returns 304. Keep `apisix-models` a constant pipe.

Give the internal published projection a content validator tied to its exact serialized bytes and version. Compute it at publication and return it with the same file lease. A generation counter alone is insufficient: enrichment can republish within a generation. Validate that the lease matches current authority before confirming an internal hit. Use an internal conditional GET with the projection's own validator, never the caller's final ETag. Preserve current-generation stale-while-revalidate for optional enrichment only.

At the front, use a bounded private cache of the filtered identity JSON and final validator. Match the route and version, effective visibility set, relevant request variants, filter revision and validated source representation. Partition further by authorization scope if output can differ for equal ID sets. Never index by URL alone. Do not cache caller headers, credentials, errors or partial bodies. Rebuild headers for each caller. For a matching internal 304 and a pinned entry, skip decoding and intersecting the source catalog again. On a miss use the existing intersection and order, then atomically publish the result. If the source cannot be validated, do not guess from elapsed time.

Use existing APISIX cache facilities within a measured entry and byte budget. A miss, eviction or oversized entry must leave normal delivery functional. Do not hold parsed catalogs or serialized bodies in the sidecar heap. Keep the existing file leases, admission limits, output bounds and generation checks. Avoid a second unbounded queue or a lock held across network I/O.

### 4. Negotiate standard HTTP compression at the delivery edge

Keep identity and gzip as the mandatory baseline for versioned `GET /v1/models` and `GET /models`. Keep the root alias on its original Sub2API list handler. Let the HTTP runtime advertise only encodings it decodes. Respect quality values, including `gzip;q=0`, and avoid double compression. Use the image's Brotli encoder at quality 6 with a 22-bit window for explicitly negotiated final bodies up to 8 MiB, after preconditions. Prefer it at equal weight. Bound synchronous work on the single worker and fall back to gzip or identity. Do not replace the global plugin list or require an external dictionary. Zstandard did not improve on Brotli at the compared settings. Keep internal JSON readable to the intersection handler.

Preserve `Cache-Control: private, no-cache` and merge `Authorization` and `Accept-Encoding` into `Vary` without dropping existing selectors. Compare the **final** representation validator after authorization and filtering. Never share a strong ETag across different encoded bytes. Preserve weak validators where the compressor weakens them. Evaluate `If-Match` with strong comparison before `If-None-Match` with weak comparison for GET. Test the final headers on the wire, including 304 and 412, not only the Lua handler. See [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-13) and [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111.html). [RFC 5861](https://www.rfc-editor.org/rfc/rfc5861.html) informs background refresh, not permission to bypass revalidation.

### 5. Make the latency attributable

In `/provider-info` separate the last catalog refresh and its source from any current connection check. Report model count, age, last successful validation, last attempt and outcome, validator availability, encoding, encoded body bytes, decoded bytes, time to headers, body read, metadata compilation and total duration. Distinguish skipped work from unavailable data. A 304 transfers zero body bytes, not zero network bytes. Automatic decompression can hide wire length. Never substitute decoded JSON size for it. Keep only bounded, scoped, redacted observations and no new probe for rendering diagnostics.

## Risks / Trade-offs

- **Stale access or changed membership** → recheck entitlements and the current projection even on a client validator hit. Test revocation and group narrowing before performance acceptance.
- **A short warm deadline can starve large changed catalogs** → measure changed-body completion separately. Keep the previous snapshot on transient failure and expose its age. Do not hide refresh failures by extending global deadlines.
- **False attribution to gzip or one provider** → compare cold, warm, changed, unchanged and stalled cases separately, with extension-only and no-extension controls. Keep public and private paths separate.
- **Cache pressure and races** → verify eviction, concurrent publication and slow-reader behavior against the existing resource envelope before enabling the fast path.

## Migration Plan

1. Establish reproducible synthetic controls first. Confirm current wire headers and clean separation of authorization and source validation. Do not activate passive logging or run paid inference.
2. Verify client conditional requests against the existing gateway, then validate the gateway optimization with old and new clients. Old clients still receive full authorized 200 responses. Old store entries without sufficient evidence need one successful refresh.
3. Require separate rollout approval. Roll back the client and front cache independently to unconditional refresh and normal authorized intersection. Discard only incompatible optimization metadata. Keep validated catalogs, permissions, compression and inference settings intact.
