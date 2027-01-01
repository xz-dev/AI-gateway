# Isolated catalog latency matrix — 2026-12-26

First loopback sample of the companion extension against a local stand-in. The separate CLI samples below do not use the optimized front gateway. No key or catalog body was saved.

The extension warm ceiling is 15,000 ms, or the caller deadline when that is sooner. This run's interrupt used a caller abort of about 40 ms. `warmCatalogDeadline` reported 40 ms for that caller and 15,000 ms with no caller deadline.

| Case | Outcome | Models | Encoded bytes | Decoded bytes | Headers | Body | Compile | Total |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold | 200 | cold-model | 75 | 75 | 13 ms | 1 ms | 130 ms | 144 ms |
| Unchanged | 304 | cold-model, same id | 0 | skipped | 1 ms | skipped | skipped | 1 ms |
| Changed | 200 | changed-model | 78 | 78 | 1 ms | 0 ms | 106 ms | 107 ms |
| Interrupted | cached | changed-model kept | unknown | unknown | unknown | unknown | unknown | unknown |

The interrupt returned in 41 ms with `The operation was aborted`. Its check time stayed at the changed refresh. The stand-in saw 4 requests. Compilation ran for the two 200 responses and did not run for the 304 or the abort.

Not measured here: live gateway hops, gzip wire size, and the default extension set. The stage times above are one sample of the extension's own timers. The CLI totals below are a separate sample.

## Isolated CLI

Pi `1.10.0-xz.520.1.ga499f530` with the working-tree companion extension, a temporary agent directory, and a loopback catalog. No proxy, no default extension set, and no live gateway. `first` is the first stdout byte. The external kill was 25 seconds and was not used. The extension warm ceiling is still 15 seconds.

| Mode | Command | First | Total | Exit | Catalog requests | Body bytes | Rows |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| none | `--version` | 0.098 s | 0.114 s | 0 | 0 | 0 | 0 |
| none | `--list-models` | 0.157 s | 0.214 s | 0 | 0 | 0 | 0 |
| none | `--list-models --refresh` | 0.159 s | 0.214 s | 0 | 0 | 0 | 0 |
| companion | `--version` | 0.105 s | 0.164 s | 0 | 0 | 0 | 0 |
| companion | `--list-models` before a snapshot | 3.369 s | 3.420 s | 0 | 0 | 0 | 0 |
| companion | `--refresh` cold | 0.266 s | 0.314 s | 0 | 1, no validator | cold body | 1 |
| companion | `--list-models` after the snapshot | 0.264 s | 0.314 s | 0 | 0 | 0 | 0 |
| companion | `--refresh` unchanged | 0.268 s | 0.314 s | 0 | 1, validator sent | 0 | 1 |
| companion | `--refresh` changed | 0.276 s | 0.315 s | 0 | 1, validator sent | changed body | 1 |
| companion | `--refresh` stalled | 15.268 s | 15.288 s | 1 | 1, validator sent | 0 | 1 cached |

The two 200 bodies were 153 bytes together. The unchanged and stalled responses added no body bytes. The stalled command exited on its own at 15.288 seconds with `The operation was aborted.; showing cached models.` That is the extension deadline, not the 25 second external kill. Compilation counts are not printed by the CLI; they remain the loopback sample above. Ordinary `--list-models` did not print the saved extension row in this temporary directory. `--refresh` did.

## Warm-list regression and correction

The companion's `tests/catalog-cli.test.ts` reproduced the missing row on `54b53b5` using the same Pi binary and three isolated processes. Pi invokes its offline phase with only stored credentials, before resolving environment overrides. The extension previously could not match an environment-only credential to the saved scope. At `6113484`, cold refresh and the next ordinary list both returned the same synthetic row. Changing only the key hid the row. The three commands together made exactly one loopback request. No timing or full-gateway conclusion follows from this check.

Run in the companion checkout with a fresh HOME, system Node/npm on PATH and `PI_CATALOG_CLI` set to the absolute Pi executable: `node --test tests/catalog-*.test.ts tests/provider-lifecycle.test.ts tests/loader-regression.test.ts tests/metadata-update-integration.test.ts tests/models-store-roundtrip.test.ts tests/plugin-proxy-isolation.test.ts`. The run passed 72 tests, including both proxy lifecycle cases and WS reload. The optional fork store branch requires `PI_FORK_ROOT` and did not run in this check.
