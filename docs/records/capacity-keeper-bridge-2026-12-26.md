# Keeper and bridge capacity controls — 2026-12-26

**Local repair verified, not promoted.** The original lock and gitlink results below are historical controls. See [the integrated pair](#integrated-pair) for the matching fixes and remaining gates. No lock, cap, production setting or gitlink changed.

## Reproduction

Use `ci/large-request/ci/keeper_bridge.py` (`546b9fa`, extended by `22ac1b2`) from the gateway root. The default test uses the PR lock, not the submodule checkout. Keeper `ef4dc093e218…` identifies image revision `d7cd0bc5`. Bridge `dede337bbe10…` identifies `3a9c76b2`. The optional last argument substitutes only a static Keeper executable. The boundary mode uses `ci/large-request/ci/keeper_boundary.py` with the locked images.

Rootless Podman 6.2.0 shared a loopback-only network namespace. No host port, pull, external provider or real credential. Keeper and bridge each had 0.5 CPU, 384 and 256 MiB respectively, no swap, capabilities dropped and a private ZFS scratch directory. Only Keeper mounted the ledger writable. The synthetic client and origin used a locally cached Python 3.13 slim image (`c7ea9065843c…`), separate from the two service limits. The fixture checks complete WS terminal JSON, not a substring from an incomplete event. It compares the ordered input at the origin and does not log bodies or authorization material.

```sh
set -eu
scratch=$(mktemp -d /var/tmp/capacity-check.XXXXXXXX)
export TMPDIR="$scratch" GOTOOLCHAIN=local GOPROXY=off CGO_ENABLED=0
(cd ci/large-request/wsclient && go build -trimpath -o "$scratch/wsclient" .)
probe=ci/large-request/ci/keeper_bridge.py
image=docker.io/library/python:3.13-slim-bookworm
python3 -B "$probe" "$image" "$scratch/wsclient"
# Separate gate. Expected to exit nonzero on the tested lock, not an allowed failure.
python3 -B "$probe" "$image" "$scratch/wsclient" --boundary
```

To compare each available revision (`b49ad9ac`, `b251c57`) separately, build it from isolated sources with the same Go 1.27.5 settings and use the executable instead of `--boundary`:

```sh
revision=b251c57
mkdir "$scratch/$revision"
git -C services/middleware/openai-api-cache-keeper archive "$revision" | tar -x -C "$scratch/$revision"
(cd "$scratch/$revision" && go build -trimpath -o "$scratch/keeper-$revision" .)
python3 -B "$probe" "$image" "$scratch/wsclient" "$scratch/keeper-$revision"
```

## Two-turn replay and count isolation

The WS client sent 16,350,000 bytes and then 1,550,000 bytes on one socket. The second create references the first response. The mock checked the initial user input, the assistant output and the next user input in order, with no remaining parent. This reproduces the size pattern, not a user's session.

| Keeper | Bridge limit 16 MiB | Bridge limit 256 MiB | 310,000-byte HTTP requests with 8,191 / 8,192 / 8,193 items |
| --- | --- | --- | --- |
| PR lock | First turn complete, then WS error 413 `request_too_large`, hop `responses-ws-sse-bridge`, `limit_bytes=16777216`. One origin call. | Both complete | 200 / 200 / 200 |
| Gateway gitlink `b49ad9ac` | Observed bare close on turn two | Both complete | 200 / 200 / **400** |
| Recovery `b251c57`, retention off | Observed bare close on turn two, not on every run | Both complete | 200 / 200 / **400** |

With the larger bridge limit the two origin requests measured 16,349,966 and 17,899,932 bytes for each Keeper. The smaller bridge limit is an induced refusal using the same bridge image, not a recreation of the old bridge binary. An early mock assumed `Content-Length`, causing a fixture 502 on chunked HTTP. The final test accepts either framing. A first log parser also missed whitespace before event values. Neither fixture error counts as product evidence.

The 8,193-item refusal produced no origin call and a 400 input error without a code. `working.go` is identical between `b49ad9ac` and `b251c57`: `maxHistoryItems=8192`, `maxHistoryBytes=64<<20`. Its array scanner maps the count overflow to an invalid-input error. Changing `MAX_REQUEST_BYTES` does not remove either bound. The refusal predates the retention work. The cause of intermittent bare closes is not established. The default lock passed this suite, both substitute builds exited nonzero.

## Exact boundary, locked pair only

Single-turn, no parent. `gen.py image` pads each client POST body or complete WS create to the listed size. The mock checks the entire generated `input` array in chunks, not byte equality of the reordered envelope. The probe checks for an internal capacity ticket at or above 64 MiB. The billing endpoint is synthetic. Counts exclude billing requests. A WS success means `response.completed`, not an HTTP status.

| Client transport | Bytes sent | Result | Origin calls | Billing checks |
| --- | ---: | --- | ---: | ---: |
| HTTP | 67,108,863 | 200 | 1 | 0 |
| WS | 67,108,864 | completed | 1 | 1 |
| HTTP and WS, separately | 245,000,000 | 200 / completed | 1 each | 1 each |
| HTTP | 268,435,456 | 200 | 1 | 1 |
| WS | 268,401,664 | completed | 1 | 1 |
| WS | **268,435,456** | **413 `history_too_large` at Keeper** | 0 | 1 |
| WS | 268,435,457 | 413 `request_too_large` at Keeper | 0 | 1 |

Both WS errors named 268,435,456 as the limit. Separately, HTTP `Expect: 100-continue` with no body returned 413 `request_too_large` at cap + 1, and 401 `invalid_api_key` at the cap without authorization. Neither reached the inference mock. These are Keeper responses, not firewall checks.

The regular `rungs.py` `ws-image-256m` case starts at `n - 33792` bytes and then tests continuation. That is not the exact-size single-frame test. Earlier isolated controls measured 268,401,639 and 244,999,975 bytes at the origin for the successful near-limit and 245 MB WS frames. No origin measurement exists for the rejected frame. The observed errors distinguished request and history checks but did not establish the cause. Matching sources were recovered after this baseline. The original 413 remains a failed control.

## Integrated pair

The fixed binaries were built with Go 1.27.5, `GOPROXY=off GOTOOLCHAIN=local CGO_ENABLED=0 go build -trimpath`, with clean VCS metadata. These are local revisions, not replacement image pins.

| Component | Revision | SHA-256 of test executable |
| --- | --- | --- |
| Keeper | `55044af8e2f22b1479c1e3025293bf6fbd356b2a` | `d868c847f3ef006e1a488e4253f9401404087e45d7cdee15c1ff50ad1eb1b02d` |
| Bridge | `a00876a5502b3fbf26335de9ab51eb6051a749e4` | `eb4a3c5e4c1a09f0a89e37ea91300c7904e999ca96b35be06fc7f03a631f1a2a` |

Keeper `76d0776` on capacity `d7cd0bc5` stopped reserving ticket space in the expanded history spool. That space had counted against the history cap even though the admission calculation excluded it. The writer now inserts the ticket on the wire. A reduced exact-cap test reproduced the old `history_too_large` and verifies the true plus-one refusal before admission. Merge `55044af` incorporates foreground `b251c57`, retaining byte-based admission, ordered handling of upstream errors before closure, and charged checkpoint acceptance. The negotiated first WS frame uses the same billing and ticket path as other frames. Producers, readers, retained tasks and journal allocations hold credits through their lifetimes.

Bridge `117a587` leases the canonical first ticket before spooling. It restores the opening brace and removes exactly 64 bytes. A development test caught a 320-byte spool for a 256-byte logical input. The committed test now verifies a 256-byte spool with identical content. Padding, duplicate tickets and unleased framing do not earn extra capacity. The original size check alone was insufficient: JSON escaping of a field name let a cap-sized frame yield an oversized POST and `response.created`. `a00876a` checks the actual rewritten length and refuses it before forwarding. A temporary direct-bridge control also expanded a 64 MiB minus one frame across the admission threshold by escaping a key. The missing ticket produced `capacity_ticket_missing` and no POST.

Use gateway fixture `c039f2e`. Rebuild `wsclient` as above. Set `KEEPER` and `BRIDGE` to the absolute static binaries built from these revisions. Omitting both still runs the historical lock.

```sh
python3 -B "$probe" "$image" "$scratch/wsclient" "$KEEPER" "$BRIDGE"
python3 -B "$probe" "$image" "$scratch/wsclient" "$KEEPER" "$BRIDGE" --retained
python3 -B "$probe" "$image" "$scratch/wsclient" "$KEEPER" "$BRIDGE" --boundary --retained
```

- With retention disabled and enabled, `store:false` got one completion followed by a named 413 at the 16 MiB bridge. Code `request_too_large`, hop `responses-ws-sse-bridge`, limit 16,777,216, no bare close and one origin POST total. Three fresh negotiated sockets each sent a 17,900,000-byte `store:true` create. All received the same bridge error at sequence zero, with no second event or extra origin call. The third admission also checks release beyond the two-operation owner limit.
- At 256 MiB both turns completed. The origin saw 16,349,966 and 17,899,932 bytes, correct ordered input and no parent. All three 310,000-byte item counts returned HTTP 200 with one correct POST each. This demonstrates delivery, not the exact timing of the historical intermittent close.
- Both 245,000,000-byte transports and the exact 268,435,456-byte HTTP and WS creates passed. The ordinary WS case used the original generated frame. An additional same-size retained client frame used `store:true`, a verified handshake and a Keeper response ID. Each made one billing check and one POST, with the complete input, no ticket member and a bounded body. At 67,108,863 HTTP bytes billing stayed at zero. At 67,108,864 WS bytes it ran once. The near-limit WS control also passed.
- Real chunked HTTP and WS uploads of 268,435,457 bytes each received 413 `request_too_large`, hop `keeper`, limit 268,435,456, one billing check and zero POSTs. The header-only 413 and unauthorized 401 controls still passed. No ticket file remained before teardown. Podman force-stopped a fixture container after its two-second grace on teardown; no fixture container or `capacity-replay-*` directory remained. This does not establish graceful process shutdown.

### Related gates

- Keeper: `go vet`, formatting, static build and 613 Go test results including subtests passed. `TestCgroupMemReader` skipped (cgroup v2 reader unavailable). The package race run reached its 12-minute overall deadline during `TestFinalJSONOwnsBytesUntilCancellationCallbackJoins/false` after 526 passes and the same skip. The race rerun from that test through the last test passed 87 results. The focused race run including that test and retention passed 45. This is split coverage, not a single green package race run. A test using `ResponseRecorder` had triggered an abort because background cancellation requires write deadlines. The test now uses a real HTTP connection and verifies the terminal too.
- Bridge: formatting, vet, static build and 161 race results passed. `TestMemLoad` requires an opt-in load run and was skipped. The earlier worker failure reported the intermediate 320-byte spool, not the committed deframing result. The parent independently verified both revisions.
- Companion `7014e65`, locked Pi 0.84.2 and relay `926a185`: the [eight-file test command](foreground-integration-2026-12-26.md#reproduce) with the same Keeper passed 408 tests. Seven cold-preparation cases skipped because this host lacks `prepareRequest`. Both provider methods, SSE and auto retrieval, strict WS, offline terminals, disabled behavior and drain/cancel controls passed. These tests use a synthetic upstream, separately from the two-hop capacity matrix. They do not authorize cross-invocation replay.

## Remaining evidence

Both Python modules passed Ruff and the five render/verdict unit tests passed. All eight PR and eleven nightly lock entries resolved locally. Earlier generator-only checks measured 3,134,946 / 3,139,052 / 3,151,804 inline bytes at 245 MB / 256 MiB / 1 GiB. The 32 MiB HTTP and WS text bodies each contained 13,666 items. Generating a corpus is not delivery. The two-hop tests removed their own containers and scratch directories, including correction of an initial namespace teardown ordering error.

No full `ladder.sh` or nightly run: the harness publishes fixed ports, can pull images, provisions a temporary Sub2API account with compliance acceptance, and records mock bodies. The two-hop run avoided those effects and left both modified AISIX fixture files alone. No production-RAM parent group, ext4 parity, full-chain memory or disk pass, fault ladder, production rollback, or rollout validation follows. Keep `large-request-capacity` open. The local repair does not complete the full-chain requirements.
