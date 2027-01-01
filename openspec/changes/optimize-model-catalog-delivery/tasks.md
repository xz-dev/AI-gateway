## 1. Establish a repeatable baseline

- [x] 1.1 Build an isolated versioned catalog fixture with configurable delays, entitlements, validators, compression and truncation. Verify it counts requests and bytes without logging keys or model payloads.
- [x] 1.2 Measure `pi --list-models` and `pi --list-models --refresh` with no extensions, the companion extension alone and the default set. Record time to first output, total time, exit status and provider row counts separately from startup and external cutoffs.
- [x] 1.3 Trace the existing versioned route locally. Measure admission wait, entitlement lookup, source transfer, filtering and response delivery. Record enforced entry and byte budgets before enabling any front cache.

## 2. Reuse the Pi catalog in the companion extension

- [x] 2.1 Coordinate the extension changes in its own repository. Verify stock Pi and fork store round trips for models, check time, ETag and scope evidence, including missing or incompatible old entries.
- [x] 2.2 Restore eligible snapshots without a network wait. Hold the fixture response open and verify ordinary warm listing completes, offline listing sends no request and cold failures stay visible.
- [x] 2.3 Send `If-None-Match` on compatible refreshes and handle 304 before JSON parsing. Verify one online request, zero body bytes, unchanged rows, advanced check time and no compiler invocation. Test weak tags and invalid 304 responses.
- [ ] 2.4 Publish validated 200 results atomically. Test changed metadata rules and datasets, missing ETags, invalid JSON, failed compilation, partial bodies and late publications after a scope switch.
- [x] 2.5 Coalesce equivalent in-flight work and bound warm refresh to the shorter of 15 seconds and the caller deadline. Verify stalled headers, stalled bodies and cancellation with controlled clocks. Check cached fallback preserves the old check time and returns failure on forced refresh.
- [x] 2.6 Verify logout, denial, endpoint changes, account rotation and wire `client_version` changes prevent unauthorized snapshot or validator reuse. Test the existing opaque error mapping.

## 3. Revalidate and compress at the gateway

- [x] 3.1 Bind the internal validator to the exact published file and lease. Test unchanged reads, same-generation metadata replacement, changed authority, late builds and source unavailability without retaining bodies in the sidecar heap.
- [x] 3.2 Cache bounded final intersections behind live entitlement checks. Verify an internal 304 skips the full source transfer and second intersection, and compare the resulting body and order with an uncached control.
- [x] 3.3 Test revoked access, narrower groups, different versions, invalid entitlements, concurrent readers, eviction and oversized entries. Confirm no cached permission decision, no stale authority and no bypass of admission limits.
- [x] 3.4 Verify transparent gzip and identity through the front route, including `Via`, `gzip;q=0`, weak and strong validators, conditional precedence, 200/304/412 headers and decoded equality. Record any existing Brotli or Zstandard support without requiring new codecs.
- [x] 3.5 Run plain-list, diagnostic refresh and inference controls. Verify no change to their status, ordering, compression, streaming or timeout behavior.

- [x] 3.6 Verify negotiated gzip on versioned `/models`, including the original Sub2API-only response, conditional requests, denial and plain controls.
- [ ] 3.7 Verify Brotli on both versioned paths, including weights, refusal, decoded equality, conditional responses, gzip fallback and isolation.

## 4. Verify diagnostics, latency and rollback

See [local projection and two-plane verification](../../../docs/records/catalog-projection-verification-2026-12-26.md) for the tested revisions and the remaining host publication limit.

- [x] 4.1 Expose scoped catalog status and stage timings in `/provider-info`. Verify 304, changed 200, cached fallback and unavailable metrics with redaction fixtures. Confirm rendering adds no network probe.
- [ ] 4.2 Repeat the isolated CLI matrix against the optimized gateway. Compare cold, unchanged, changed and interrupted transfers. Record model equivalence, body bytes, compilation counts, stage times and the extension-specific deadline separately from total CLI time.
- [ ] 4.3 Rehearse disabling the client and gateway optimizations independently with old and new peers. Confirm authorization and ordinary delivery remain intact. Run the affected regression suites and `openspec validate --all --strict`, then record results and any remaining rollout gates.
