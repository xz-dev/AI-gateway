# Catalog projection and two-plane checks — 2026-12-26

Local candidates only. No private configuration, live provider, production check or rollout. These results supersede the handler-only compression observations and the initial missing-row CLI sample, not the pending latency or rollback matrix.

## Companion

`00aa8dc`, `d3106bc`, `a9cf461`, `eff7126`, then `7014e65` in `openai-api-pi-extension`. Use a fresh HOME, system Node, `PI_CATALOG_CLI` pointing to the isolated Pi executable and `PI_FORK_ROOT` to its built source tree (`a499f530ec`).

```sh
node --test --test-concurrency=3 --test-timeout=24000 tests/catalog-*.test.ts tests/models-store-roundtrip.test.ts tests/provider-lifecycle.test.ts tests/loader-regression.test.ts tests/metadata-update-integration.test.ts tests/metadata-compile-worker.test.ts tests/model-selection.test.ts tests/recovery-observability.test.ts
```

115 passed, none skipped. The optional fixture paths were set. A prior run on `eff7126` also included `tests/plugin-proxy-isolation.test.ts` (117 passed). A broader run including the entire durable-provider file reached an external 48 s cutoff. Its targeted real-loader case passed separately. One earlier denial test and one earlier late-response test failed intermittently; the final scoped run passed. The latter fixture now waits for request receipt, not a scheduler turn. No single cause is established for both failures.

- Without projection binding, a YAML change left an excluded model visible offline. A package update left a 64,000-token window instead of 640,000. Both now invalidate the old validator. The following unchanged request can use 304 without compilation. A syntactically valid partial 206 is rejected.
- Scope includes the effective route, client version, credential, loaded proxy and CA, local rules, selected package versions and generation, and projection revision. A blocked proxy cannot authenticate a direct snapshot. Rotation, denial, opaque 404, logout synchronization and old entries were tested. The API key, raw validator, model records and proxy credentials are absent from the status rendering. The registered `/provider-info` handler adds no request. Unknown encoded length is not decoded size.
- **2.4 stays open.** Pi's `publish` writes the store before running `update`. Changing rules during a queued write can leave an incompatible last entry on disk. Its rows and validator are rejected and a restart can need one cold load. `eff7126` tried restoring the previous entry, but a second registry could already have published a newer one. `7014e65` removes that blind rollback. The two `queued Pi write` cases cover an independent newer writer and the cold miss. A cross-registry conditional commit is not part of the tested public store API. Do not modify Pi's store directly or claim that a stale write cannot occur.

## Gateway

`29de8ed` adds the missing sidecar HTTP conditional response. Earlier lease hashes alone never produced an HTTP 304. Before the change a failed new-authority build could also serve the previous 200. The versioned endpoint now checks current authority against the leased generation before serving or validating. Sidecar server, output and authority tests: 36 passed. TypeScript `--noEmit` passed.

`b9cab53` and `ed821fe` fix the front. A separator inside a model ID formerly aliased another entitlement set. Keys now encode lengths. The cache charges the key, source tag, final identity tag and filtered bytes against 8 MiB and 32 entries per worker. This is retained string accounting, not a process RSS measurement. The handler rejects ambiguous and incomplete entitlements, does not treat read failure as validation, and shapes an upstream 401 without reading a close-delimited denial body. Cached hits do not hash the body again.

```sh
# From the gateway checkout, with existing dependencies and cached images only
(cd services/routing/model-catalog && node --test tests/server.test.ts tests/outputs.test.ts tests/authority.test.ts)
podman run --pull=never --rm --network none -v "$PWD/services/firewall/apisix/lua:/work:ro" --entrypoint /usr/local/openresty/bin/resty docker.io/apache/apisix:3.20.0-debian /work/model_list_intersection_test.lua
AI_GATEWAY_RUNTIME=podman bash ops/scripts/tests/test-catalog-routes.sh
bash ci/test-catalog-chain.sh
```

23 Lua contracts passed. `test-catalog-routes.sh` uses isolated planes with synthetic upstreams. `catalog_wire.py` checks four concurrent readers, fresh checks, revocation, narrowing and 200/304/412 on the wire. APISIX 3.20.0 delivered 1,269 identity bytes or 77 gzip bytes, with identical decoded content. Via allowed gzip, `gzip;q=0`, `br` alone and `zstd` alone returned identity. Gzip uses a weak tag on both 200 and 304. Identity uses a strong tag. `If-Match` failures take precedence. Vary preserves upstream selectors. Plain order, uncompressed diagnostic POST, incremental SSE, 64 MiB and 64 MiB + 1 controls passed. No inference route or timeout was changed. An initial operator-listener 502 did not recur after a rerun; the test now waits for the actual diagnostic route and stub before probing.

`e3ed1d3` runs **both APISIX planes together** with the real model-catalog HTTP service, membership and file publication. Only entitlements and inventory inputs are synthetic. The same sequence passed twice. The source column counts actual sidecar responses, not frontend status or TCP framing.

| Request | Fresh entitlement checks (cumulative) | Sidecar status / body bytes | Front status / body bytes |
| --- | ---: | --- | --- |
| Cold | 1 | 200 / 343 | 200 / 226 |
| Unconditional repeat | 2 | 304 / 0 | 200 / 226, byte-identical |
| Matching client validator | 3 | 304 / 0 | 304 / 0 |
| Narrower group, old validator | 4 | 200 / 343 | 200 / 119, one allowed row |

The fixture does not measure the installed default extension set, CLI compiler calls, production capacity or a live rollout. Use separate controls for those claims.
