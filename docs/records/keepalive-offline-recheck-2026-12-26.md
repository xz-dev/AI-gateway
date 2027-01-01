# Keepalive proxy offline recheck — 2026-12-26

Source: `git archive a008729` from the gateway proxy submodule's local `origin/main` reference. This is not the dirty checkout at `09fb8de`, nor evidence of the currently deployed revision. No remote update or service change.

In the clean archive, with Go 1.27.5, `GOPROXY=off`, `GOTOOLCHAIN=local` and a temporary directory outside the source tree:

- `gofmt -l *.go` listed no files. `go vet ./...` and `go build -o ./proxy ./...` succeeded.
- `go test -race ./... -count=1 -json` passed (package elapsed 19.478 s).
- `uv run --offline --no-project --with-requirements test/sdk/requirements.txt python -B -m unittest discover -s test/sdk -v` passed 6 tests in 7.259 s. These exercise loopback SSE, not the WS client matrix.

At `a008729`, tasks 3.1 and 3.2 were still open. Do not replace the combined release with a pre-integration worktree.

## Relay main follow-up (local only)

The later runs used the clean `926a185` binary (`vcs.modified=false`, SHA-256 `073c8871bf78bbdf9aceb0de89f8284b39fe6146512ec60dc0da0d94e172e9c8`). The diff through `8cd2378` changes only tests. No Pi, client or runtime change. Use Node 26.15.1 and a fresh isolated home. `RELAY` points to the executable. `STOCK`, `FORK` and `LOCKED` are separate `git archive 5d6e1c5` companion copies with transport dependencies and their respective `@earendil-works` peers: published 1.10.0, downstream `a499f530ec` and locked 0.84.2. `SDK` is a directory with `openai@6.40.0` and `ws@8.21.3` installed. Run from proxy `main`:

```sh
for enabled in false true; do
  home=$(mktemp -d /var/tmp/relay-host.XXXXXXXX)
  env -i HOME="$home" TMPDIR="$home" PATH=/usr/bin:/bin PI_OFFLINE=1 WS_RESPONSES_KEEPALIVE="$enabled" \
    timeout 48 /usr/bin/node test/ws/pi-matrix.mjs "$RELAY" "$STOCK" "$FORK" "$LOCKED" || exit 1
done
home=$(mktemp -d /var/tmp/relay-sdk.XXXXXXXX)
env -i HOME="$home" TMPDIR="$home" PATH=/usr/bin:/bin timeout 45 /usr/bin/node test/ws/responses-sdk.mjs "$RELAY" "$SDK"
```

- `eae4477`: both `stream` and `streamSimple` on all three Pi SDK trees passed startup, mid-turn, late 504 and abort after a 26.5 s gap. Each setting passed 24/24, with 24 connections, 30 creates (six second turns on reused sockets), no extra messages or HTTP requests, and all six aborts closed upstream before cleanup. Each run reported 114 Pings, 114 Pongs and zero misses. Application heartbeats: 24 enabled and zero disabled. Successful turns returned the expected text and two fixture tokens. The disabled control demonstrates transparency, not a client timeout.
- `8cd2378`: the independent raw text and OpenAI Node `ResponsesWS` consumers passed 7/7 on `/responses`, with seven connections, eight creates and one forwarded cancel. The SDK received the real startup and mid-turn 504 once per case, never a success in its place. A cancel suppressed heartbeats but did not suppress the origin's terminal. A reused socket delivered the second turn. No upstream heartbeat or replay. A separate temporary frame-level probe passed 90 assertions across seven cases after correcting two harness errors (socket attachment timing and treating legitimate reframing as failure). The committed test checks message bytes, not individual TCP reads.
- These are one-interval synthetic tests. They do not verify a 343 s wait, every consumer, the deployed Codex/Hermes or Bot clients, provider cancellation, or public ingress. The Pi matrix uses the provider entry points, not a full TUI.

### One real 343-second startup gap — 2026-12-27

A separate loopback test built the proxy from `6124a150844435bca3a3be81de610cd456eab275`. It used companion `126f9a1` with the isolated stock Pi 1.10.0 SDK tree, `streamSimple`, `websocket-cached`, no provider retries, application heartbeats enabled and a 15-second Ping interval. The synthetic origin accepted one create, then sent no application message for **343,013 ms**, including no response ID. Provider elapsed time was 343,399 ms. One connection delivered one exact text result, one `done` with stop reason `stop`, and two usage tokens (one input, one output). The proxy reported 13 application heartbeats, 22 Pings, 22 Pongs and zero misses. The origin saw no other application message or HTTP request. The local proxy readiness check was separate.

The first two dual-tree commands hit their 375-second process limit. The first had no stage evidence. The second reached readiness at 133,208 ms and both creates at 133,662 ms, leaving less than 343 seconds. The successful single-tree control used a 570-second outer limit and a separate 358-second post-readiness guard. It did not shorten the silence. The proxy source, artifact and stage counters were independently checked, not a second 343-second run. This does not demonstrate a dual-tree long wait, public ingress, installed Codex, Hermes or Bot clients, or oversized HTTP passthrough.

## Early HTTP rejection and oversized input

`TestResponsesEarlyRejectionWire` sends 8,192 of 20,000 declared bytes. The origin rejects after one byte. The original test failed twice in 20 paired runs and once in 36 focused runs: status 413 and exact prefix intact, then a TCP reset instead of unexpected EOF. Changing only the origin read to 4,096 bytes or only the client write to 128 bytes each passed 80 truncated runs. An earlier 18 s paired overlay run timed out after 36 pairs. These controls show timing sensitivity, not proof of which socket had unread bytes.

`4660f5d` keeps the original load. It requires the exact 413 and prefix plus `io.ErrUnexpectedEOF` or `ECONNRESET` for truncation. Normal EOF, a timeout and any other error fail. A complete refusal still requires an empty body and clean end. With `-race`, 100 truncated and 20 complete repetitions passed. On Go 1.27.5, formatting, vet, build and the full race suite passed (295 including subtests, zero skipped). The offline Python SDK suite above passed 6/6. The immutable-tag guard passed 9/9. No new pinned-toolchain or live run.

Task 3.1 remains open. `TestLargeResponsesEligibilityUsesCompleteJSON` uses a 32-byte test inspection limit. Valid identity and gzip foreground documents above it receive a neutral comment. Gzip background and trailing-garbage controls receive none, and the upstream gets the expected plaintext. The later streaming inspection contract therefore does not guarantee the old blanket oversized passthrough behavior. A green suite is not approval to change that acceptance criterion.

### WS option isolation, real 8 MiB boundary

A clean build of `8cd2378` passed formatting, vet, build, all 295 Go race results and all six offline SDK tests again. A separate loopback run toggled only `WS_RESPONSES_KEEPALIVE=false/true`. Both used `WS_PING_INTERVAL=15s`, `MAX_INSPECT_BODY_BYTES=8388608`, `HEADER_WAIT=25ms`, `IDLE_INTERVAL=2s` and a synthetic origin silent for 150 ms. The ten cases each reached the origin exactly once. The decoded POST bytes, real terminal at sequence 42 and seven fixture usage tokens were identical with either setting.

| Control | Plaintext bytes | Neutral SSE comments, off / on |
| --- | ---: | ---: |
| Complete foreground, identity or gzip | 8,388,633 each | 1 / 1 |
| Gzip background flag after padding | 8,388,651 | 0 / 0 |
| Gzip trailing garbage | 8,388,635 | 0 / 0 |
| GET with `starting_after=41` | 0 | 0 / 0 |

Thus WS activation does not change these HTTP outcomes. The streaming proxy preserves the oversized request bytes but can add a downstream SSE comment for valid foreground input in **both** modes. This does not demonstrate unconditional response passthrough or test production ingress.
