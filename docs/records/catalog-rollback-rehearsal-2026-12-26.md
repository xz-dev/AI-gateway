# Catalog rollback rehearsal — 2026-12-26

## Two-plane CLI matrix (`c98321a`)

**Rollback to `004e107` is blocked.** Both fronts returned an empty 404 after revocation and neither contacted the catalog source. Pi exited 1, but the old companion still displayed one previously authorized row on both fronts. This is a local stale listing, not proof of gateway access. That revision restores stored models before the fetch and does not clear the snapshot on denial (`index.ts:874–902`). Do not use it as a safe rollback. The new companion `7014e65`, including the no-tag control, displayed zero rows on both fronts after revocation.

Use the cached images named in `ci/test-catalog-chain.sh`, system Node/npm, the isolated Pi `1.10.0-xz.520.1.ga499f530` binary, and a local companion clone containing both commits. Use clean archives, not a configured Pi home. Set `COMPANION` and `PI_CATALOG_CLI` to absolute paths.

```sh
set -eo pipefail
work=$(mktemp -d /var/tmp/catalog-peers.XXXXXXXX)
for pair in current:7014e65 old:004e107; do
  dir="$work/${pair%:*}"
  mkdir -p "$dir" "$dir/home"
  git -C "$COMPANION" archive "${pair#*:}" | tar -xf - -C "$dir"
  (cd "$dir" && env -i PATH=/usr/bin:/bin TMPDIR=/var/tmp HOME="$dir/home" npm_config_cache="$HOME/.npm" npm ci --offline --ignore-scripts --no-audit --no-fund)
done
PI_CATALOG_CLI="$PI_CATALOG_CLI" CATALOG_CURRENT="$work/current" CATALOG_OLD="$work/old" bash ci/test-catalog-chain.sh
```

The optional matrix exits **2** after both fronts report the legacy denial failure. Without Pi variables, the basic two-plane check still passes. `previous` uses the pre-cache Lua handler from `bfdb558` with the same gzip configuration, inner APISIX and current sidecar. This isolates the front optimization, not an entire historical deployment. `no-tag` withholds the final ETag at the measurement tap in a new home. It disables conditional requests, not authorization checks or snapshot binding. It is not a production switch.

All modes use synthetic loopback inside a network-disabled namespace. Each peer keeps one HOME, key, base URL and client version. Only the fixture changes entitlement, drops half a response, or withholds headers. The tap reads the front body before sending it to Pi and adds a known length. Its byte count excludes framing. Instrumentation on the disposable companion copy counts actual calls into metadata compilation, not worker launches. New-client stage data comes from its status at exit. A local procward glibc compatibility warning occurred in the slim container. No CLI process reached the external 25 s cutoff.

One two-row sample, optimized front and current client. Times in ms; first is first stdout byte. Header/body/compile/total times measure the extension only. A dash means skipped or unavailable, not measured zero.

| Case | First / CLI total | Exit / rows | Front bytes / delivered | Compiles | Headers / body / compile / total |
| --- | ---: | ---: | ---: | ---: | --- |
| No extensions, version | 166 / 175 | 0 / 0 | 0 / 0 | 0 | — |
| No extensions, forced / ordinary | 96 / 106, 117 / 127 | 0 / 0 | 0 / 0 | 0 | — |
| Companion, version | 103 / 116 | 0 / 0 | 0 / 0 | 0 | — |
| Cold forced | 4933 / 4950 | 0 / 2 | 116 / 116 | 1 | 17 / 4 / 15 / 40 |
| Ordinary warm | 270 / 282 | 0 / 2 | 0 / 0 | 0 | offline |
| Unchanged forced | 407 / 423 | 0 / 2 | 0 / 0 | 0 | 5 / — / — / 10 |
| Narrowed | 289 / 304 | 0 / 1 | 104 / 104 | 1 | 4 / 0 / 4 / 11 |
| Truncated | 265 / 278 | 1 / 1 | 116 / 58 | 0 | 4 / — / — / 9 |
| Headers stalled | 15227 / 15238 | 1 / 1 | 116 / 0 | 0 | — / — / — / 15003 |
| Revoked | 236 / 245 | 1 / 0 | 0 / 0 | 0 | 3 / — / — / 4 |

The unchanged current client got 304 on both fronts. The optimized front received zero internal body bytes; the old handler downloaded 343. With no ETag or the legacy client, the same request got 200 and compiled once on either front. The stalled client used the 15 s extension ceiling. Every non-denied row assertion checked identity and order. These are not representative-size latency measurements. The original configured default extension set was unavailable in the isolated home. The cause of the historical minute-long refresh remains open. OpenSpec 4.2 and 4.3 stay unchecked.

## Isolated dependency-upgrade comparator — 2026-12-27

Companion `bd992705ef5400167eada8abcdfa0755ee80ae48` used its own lock: Pi AI and coding-agent 1.12.0, OpenAI 7.80.0. Neither `index.ts` nor the catalog tests changed from `126f9a1`. This comparison used an offline archive, synthetic loopback servers and clean homes, not an installed client. The first combined command hit its 60-second external cutoff for an unknown reason. Separate processes, the subsequent combined run and an independent replay passed. With Node 26.15.1, run in the prepared copy:

```sh
node --test --test-concurrency=1 --test-timeout=15000 tests/catalog-scope.test.ts tests/catalog-revalidate.test.ts tests/catalog-publish.test.ts
OPENAI_API_EXTENSION_UNCONDITIONAL_CATALOG_REFRESH=1 node --test --test-timeout=15000 tests/catalog-scope.test.ts
```

The first command passed 15 tests, the second six, without skips. These include denial, rotation, invalid and valid 304s, partial and late results. The unconditional refresh control compiled each authorized online 200 without sending a validator, kept scoped offline restore, then cleared both stored and in-memory rows on denial.

Pi 1.12.0 still checks the registry's generation before and after `modelsStore.write` or `delete`, before updating memory (`pi-ai/dist/models.js`, `publishProviderModels`). The file lock protects a replacement or deletion but does not compare a generation from another registry (`pi-coding-agent/dist/core/models-store.js`). This source check is not a store-race test. Neither a full default-set CLI run nor a safe historical rollback was demonstrated. The recorded `004e107` denial failure stands.

## Same-home downgrade and restart — 2026-12-29

Stock Pi 1.12.0 with only the companion loaded reported `Unknown option: --refresh` for
`pi --list-models --refresh`. It exited 0 with no companion rows and **zero requests** in a fresh home.
The earlier two-plane CLI results used a different host. Do not count a stock listing as a forced refresh.

Three isolated loopback scenarios each shared one synthetic home across eight fresh processes. The host
stayed at stock Pi 1.12.0. The companion changed from `849be035` to `bd992705` (same lock) or `01fb7c9`
(older dependency lock), then back. The third scenario repeated the same-lock transition with
`OPENAI_API_EXTENSION_UNCONDITIONAL_CATALOG_REFRESH=1` on the prior version only.

For each online phase, load the extension with `createAgentSessionServices`, then call
`modelRuntime.refresh({providers: ["openai-api-extension"], allowNetwork: true, force: true, signal})`.
Check the returned provider error map and available rows, not just process exit. For offline checks use
`pi --offline --no-extensions -e <entry> --list-models`. Keep the endpoint, test credential and `@self`
metadata fixed. Change only the synthetic model list and response status.

| Phase | Conditional | Unconditional control | Rows |
| --- | --- | --- | ---: |
| Current seed | 200, 132 B | 200, 132 B | 2 |
| Prior offline listing | No request | No request | 2 |
| Prior revalidation | 304, 0 B | 200, 132 B | 2 |
| Prior narrowed list | 200, 72 B | 200, 72 B | 1 |
| Prior denial | 404, 0 B | 404, 0 B | 0 |
| Prior then current offline restart | No request on either | No request on either | 0 |
| Current reauthorization | 200, 132 B | 200, 132 B | 2 |

All three denials produced one provider error and removed the provider entry from `models-store.json`.
Neither restart restored it. Reauthorization sent no validator. These checks cover the companion transitions,
not the original default extensions, both APISIX planes, concurrent store writers or rollback to `004e107`.

## Earlier stand-in (not rollback acceptance)

Local rehearsal only. Nothing was deployed, restarted, or pushed. There is no runtime switch: dropping the client's stored validator makes the next refresh unconditional, and restarting the gateway worker drops the in-memory intersection cache. Validated catalogs, permissions, compression, and inference settings stay in place.

## Peers

- Old client, no usable validator: a 304 is a failed refresh, not a success. A cold request still publishes the authorized 200. A scope mismatch does not send another scope's validator.
- New client, matching validator: the 304 keeps the same model id, sends no body, and skips compilation.
- Gateway cache cold or evicted: the intersection is computed again. The cached 304 body matches that uncached result. A narrower entitlement, another version, a denial, or a bad entitlement document does not reuse the old body. The plain list does not vary by `Accept-Encoding`.

## Suites

- Extension catalog tests: 20 passed after comparing the cached fallback with the persisted check time. One earlier run failed because the status stamp and the persisted stamp differed by 1 ms. That comparison was the test's mistake, not a lost catalog.
- Front Lua contract: 20 passed.
- `openspec validate --all --strict`: 28 passed, 0 failed.

## Still closed

Production rollout is not approved. The three initial failures below were later covered by the [focused verification](catalog-projection-verification-2026-12-26.md). The earlier stand-in did not cover the second proxied catalog request after login, reflected proxy credentials, or WebSocket reload package paths.
