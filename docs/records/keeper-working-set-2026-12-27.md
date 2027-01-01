# Keeper `working_set_unavailable` — 2026-12-27 UTC

**A cache admission bug was reproduced and fixed locally.** The incident is consistent with this bug, but the deployed logs cannot identify the rejection branch. This is not the proxy's `upload decoder busy` error. No settings, image pins or production services changed.

## What the running version showed

A bounded read-only check matched the running Keeper image to `ef4dc093e218…` ([release record](maintenance-capacity-closeout-2026-11-09.md), source `d7cd0bc5d07b8e5042c1f10cf904dcfbc79ea96e`). From 12:02:30 to 12:32:30, Keeper logged 483 WS turns. Of these, 457 had status 200, two had 502 and 24 had 503. All 24 had `previous=true`, `stored=false` and no logged error code. Their durations ranged from 4 to 165 ms. Another 347 turns with a parent returned 200. The deployed `processClient` calls `finishLog(status, "", id)` for a locally rejected create. `store_bytes` measures retained payload, **not** free metadata. Neither the live metadata balance nor the cause of any individual refusal is known.

The check saw no cgroup OOM or OOM kill. A point-in-time sample does not rule out earlier pressure. The cgroup headroom guard has its own `insufficient_memory` code, as does host ledger contention (`capacity_busy`). `workingError` in `working.go` also maps otherwise unclassified failures to `working_set_unavailable`, including a transient spool budget refusal or a snapshot metadata refusal. A full socket queue can return the same event. No request, session or response identifiers were collected. No inference or production load test ran.

## Reproduction and repair

The store could admit aliases and socket pins right up to its metadata limit. Reading one of those histories then needed another 128 bytes for a temporary pin (`store_lifetime.go`, `snapshot`). Even with no other readers, an accepted history could no longer be read.

- Two HTTP aliases shared one item. At 700 bytes of total metadata, 127 bytes free gave the reported 503 before any upstream send. With 128 bytes free the same continuation succeeded. Removing only the synthetic filler alias also restored service. Failed reads did not change the parent or leak credits.
- A fresh native WS connection with a single create reproduced the 127/128-byte boundary with 694 bytes of metadata. This needs neither pipelined creates nor extra client data frames.
- One spare slot was insufficient. Holding one snapshot open blocked an independent HTTP continuation at another valid parent. A second control used 928 same-length aliases. In both cases the new admission policy kept the recent parents readable.

Keeper `d80d55382ba5d950619c03e9a02b167b340717e4` uses the existing LRU eviction at admission. Its target allows one temporary pin per retained alias or socket pin, capped by the input pool divided by the expansion's parse credit. The upper bound is 141 pins (18,048 bytes), not a new connection limit. The actual metadata limit and the check before acquiring each read pin are unchanged. This can evict old aliases earlier or leave a new result uncached. Multiple concurrent readers of a single parent can still exhaust a small store.

A separate hot-cache test inserted 928 aliases with shared content into a 130,464-byte metadata budget. The deployed source refused the second held snapshot. The fix held 141 snapshots for different parents, admitted another alias during the reads and retained the expected 800 most recent aliases. The next read hit the hard limit. All leases drained and the new alias was readable afterward. This exercised the actual store, not 141 network requests.

The first candidate counted active read leases again. A write then evicted a second alias or refused a same-socket pin replacement. The final change counts committed read leases separately under the mutation lock. They remain fully charged until successful cleanup. A zero-byte socket pin is not a read lease. Tests check actual records, counters, rollback, release and the original wire inputs. No read deletes a parent to make room.

Run the focused tests in an isolated checkout with a private disk-backed `TMPDIR` and cached Go dependencies:

```sh
GOPROXY=off GOTOOLCHAIN=local GOMAXPROCS=1 go test -race -mod=readonly -p 1 -count=3 \
  -run '^Test(ConcurrentContinuationAtMetadataLimit|NativeContinuationAtMetadataLimit|AdmissionWithActiveSnapshot|PrivatePinReplacementWithLiveReader|LifetimeSnapshot.*|IndependentProductionSnapshotPreservesLRU)$' .
```

`go vet` and `go build` passed. The broader selected race run had 155 named pass events and one environment skip (`TestCgroupMemReader`). The separate retention test tree at `556e4ab` plus the same fix and cancellation/expiry controls passed 54 named events. These are not full CI, deployed cgroup validation or release artifacts.

## Transport and diagnosis

With companion `bd99270` and Pi 1.12.0, a WS `error` frame **with numeric status 503** and an HTTP 503 with a nested error produced the same displayed text. Each application error used one create or one POST inside one invocation. A WS error without status instead rendered a connection error. An upgrade rejection used four handshakes and zero creates. The Pi outer retry classifier separately considered the displayed error retryable. This does not show that the user's client retried or that an arbitrary 503 is safe to replay.

A separate queue control blocked terminal processing and added two client application frames. A queue 503 could precede completion of the active turn, even when the extra frames were not creates. That is not evidence of a queue failure in a sequential client. The deployed proxy sends its Responses keepalive toward the client, not upstream into Keeper's data queue. No retry or queue policy changed.

## Independent offline image check

All 145 files matched an archive of `d80d55382ba5d950619c03e9a02b167b340717e4`. The cached Go 1.26.7 Alpine builder ran without network access, verified the three locked modules and reproduced the static `linux/amd64` executable. A separate scratch build used this executable, an empty store and the Dockerfile's runtime directives. Two independent, rootless Podman VFS stores built and imported the **unmodified Docker archive**. This was not a push or a build of the retention branch.

| Object | SHA-256 |
| --- | --- |
| Executable | `95c3d48617daa80749eb9b31bfe47ee00003e2912676f3fe3f0b01203a5f0f11` |
| Image config before and after import | `fce59a15ae20f99b4e34dec0ad2c269a555e07195e0dd373cc4925d9b7a5cced` |
| Docker archive | `aec0ceca16a6317fa4caf4d01bafe058a7d5d21deaa690fa4d2410ea52a58ea3` |

The first check looked under `Config.Healthcheck` and stopped before launch. Podman 6.2 reports `Healthcheck` at the top level of image inspection. The Docker config blob contains `config.Healthcheck`. The corrected check verified both stores and the archived config independently. It did not insert a missing health check or rewrite the archive. The layer digest, executable bytes and mode 0755, empty 0700 store owned by 65534:65534, runtime user, entrypoint, port 8080, revision and health command matched.

The imported image ran without external networking or capabilities, with one CPU, 384 MiB and no swap allowance. The packaged `healthcheck` command returned success against loopback. The process had no restart or OOM kill and stopped with exit status zero. This tests startup and liveness only. Automatic scheduling of the check, continuation pressure, CI on Go 1.26, arm64 and published provenance remain separate gates. None of the three hashes above is a registry manifest digest.

## Release boundary

The fix branches from the capacity release alone. Do not substitute a retention prototype or the older main branch. The existing capacity publisher checks a specific old parent. A reviewed independent image with a verified source revision and digest is required. Follow the [guarded component rollout](../ansible-operations.md#guarded-component-rollout) with a fresh scoped plan and rollback snapshot. **Recreating Keeper interrupts active streams and wipes stored continuation history.** Reverting the image does not restore that history. This requires a suitable maintenance window. A drop in errors immediately after clearing the cache would not prove this fix. Compare parent-bearing outcomes only after normal traffic restores comparable cache pressure.
