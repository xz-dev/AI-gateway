# Tier A: shared offline contract

Scope: [D2 and D5](../../../openspec/changes/large-request-capacity/design.md),
[task 4.1](../../../openspec/changes/large-request-capacity/tasks.md). This is a
test contract, not a statement about deployed forks.

## Ingest

Apply the same Tier A value list on each covered path:

| Hop | Covered path (not the full-body fallback) | Tier A |
| --- | --- | --- |
| Sub2API | `/v1/responses`, `/backend-api/codex/responses` | list below |
| CPA | codex, claude, openai-compat without full-body hooks | list below |
| AISIX | native targets without guardrails | list below |

- String `image_url` (including `input_image.image_url`), `image_url.url`
  (including chat), `input_file.file_data`, Anthropic `source.data`, and any
  string value that is a `data:` URL. Do not generalize to arbitrary `url` or
  `data` keys. Keep other text and tool outputs inline regardless of size.
- With spooling enabled, externalize eligible values at **T = 64 KiB** or
  larger by default. The boundary fixtures use unescaped ASCII value bytes,
  excluding quotes. They do not settle raw versus decoded escape accounting.
- Before scanning, draw a fresh random 128-bit nonce. Substitute a fixed-width
  ASCII JSON string with layout `<nonce prefix><blob index>`. The prefix
  identifies this request; the index selects a blob within it. D2 does not
  prescribe delimiters, encoding or index width. A component test must inject
  its own prefix into the input with a controlled nonce: expect explicit 500
  `marker_collision`, no retry or send. An unresolved marker at egress also
  requires 500 before sending. Never expose markers to clients or upstreams.
- Validate replaced values like the original parser, including controls, UTF-8,
  escapes and surrogate handling. Parse the skeleton with that parser. Count
  remaining JSON bytes including markers while reading. S is 16 MiB without a
  ticket, 8 MiB with one. Each hop must also fit
  `S_h <= (mem_limit - 32 MiB - idle) / k_skel,h`. Report a lower measured
  bound and obtain confirmation before lowering S. Stop at the first byte over
  the applicable limit: 413 `request_too_large` naming the hop and inline limit.

## Transform and compare

Run existing edits on the skeleton. Logs, tees and error capture get only the
marker-redacted skeleton, never blob bytes. Preserve capture prefix lengths.
Splice original bytes on raw gjson/sjson paths, Go JSON escaping after marshal
(including `\u003c`, `\u003e`, `\u0026`), and serde escaping on AISIX.
Compute `Content-Length` from the segments. Re-read blobs positionally on each
attempt. Hash, sign and compress the reconstructed content, not placeholders.

Run `python3 -B ci/large-request/contract/corpus.py` to check fixture integrity.
Add `--emit` to stream JSON Lines. Decode `body_b64` once; **do not parse and
reserialize** before replay. `external` lists expected value paths at ingest
when accepted, not after edits. `null` means compare parser decisions first.
`differential` and `rejection-parity` are test lanes, not universal verdicts.
Use the matching API or the component's JSON seam for parser-only shapes.

For each hop compare identical bytes in legacy and enabled modes under the same
route, edits and deterministic signing inputs. Compare acceptance, status and
client response. For accepted requests verify placement, upstream bytes,
length, session hash, signature and retry/fallback body hashes against legacy
for each target. Split reads inside escapes and multibyte characters; fuzz
chunk boundaries separately. Include the existing [real-shape generator](../gen.py)
in component runs. Check spool cleanup on success, abort, early close and panic.
The fixture integrity check alone runs none of those component tests.

## Strict parser probes

Use clean disposable archives, not a working checkout or deployment. Set
`CPA`, `SUB2API` and `AISIX` to absolute paths for `6c19ca641c`, `5c5204fa`
and `e26168b` respectively. Use a private, disk-backed scratch directory and
cached dependencies. Run these commands from the gateway root in Bash:

```bash
umask 077
export TMPDIR=$(mktemp -d /var/tmp/capacity-parser.XXXXXXXX)
export GATEWAY_CORPUS="$TMPDIR/corpus.jsonl" GOPROXY=off GOTOOLCHAIN=local
probes="$PWD/ci/large-request/contract/probes"
python3 -B ci/large-request/contract/corpus.py --emit > "$GATEWAY_CORPUS"
cp "$probes/common_test.go" "$probes/cpa/adapter_test.go" "$CPA/internal/bodyspool/"
cp "$probes/common_test.go" "$probes/sub2api/adapter_test.go" "$probes/sub2api/mixed_test.go" "$SUB2API/backend/internal/pkg/bodyspool/"
(cd "$CPA" && go test -count=1 -v -run '^TestGateway(Corpus|InlineBudget|EscapePosition)$' ./internal/bodyspool)
(cd "$SUB2API/backend" && go test -count=1 -v -run '^TestGateway(Corpus|InlineBudget|EscapePosition|MixedViews)$' ./internal/pkg/bodyspool)
```

Run the Rust probe separately. It uses the package's existing private test
helpers. Include it once in the disposable copy of `skeleton_tests.rs`:

```bash
export GATEWAY_PROBE="$probes/aisix.rs" CARGO_TARGET_DIR="$TMPDIR/target"
printf '\ninclude!(env!("GATEWAY_PROBE"));\n' >> "$AISIX/crates/aisix-proxy/src/skeleton_tests.rs"
(cd "$AISIX" && cargo test --offline --locked -p aisix-proxy --lib skeleton::tests::gateway_raw_contract -- --exact)
```

Each probe checks its own parser and repeated splice bytes before checking
blob counts against `external`. Null has no count requirement; `[]` requires
zero blobs. Counts do not prove correct placement for multiple equal-size
values. Both Go revisions **fail** `escapes-unicode` and the escaped form of
`TestGatewayInlineBudget`. Both also fail all three positions in the separate
`TestGatewayEscapePosition` probe. It moves one `\u0041` between the first,
middle and last positions without changing wire length or decoded value. It
checks placement and replay without a budget, then uses a test-only 64 KiB
budget. Do not treat a successful byte replay as a placement pass. Retain these
failures. See the [replay record](../../../docs/records/capacity-corpus-replay-2026-12-27.md#escape-position-control).
Remove only the disposable source copies and scratch directory after the run.

`TestGatewayMixedViews` also fails on unchanged Sub2API `5c5204fa`: neither
`image_url` nor `source.data` was externalized. This separate probe checks
placement by path, including an identical `text` value that must stay inline.
It reorders and repeats the two ranges as raw, Go JSON with HTML escaping off,
and default Go JSON. It checks exact length and bytes, pauses one reader and
uses two others before resuming. This tests the splice interface, not actual
retry dispatch or which encoders a production handler uses.

## Keeper and bridge wire control

Use the [rootless replay setup](../../../docs/records/capacity-keeper-bridge-2026-12-26.md#reproduction).
Build static binaries readable and executable by the container user inside
private scratch. Run from the gateway root with cached images only:

```sh
probe=ci/large-request/ci/keeper_bridge.py
python3 -B "$probe" "$image" "$scratch/wsclient" --corpus
python3 -B "$probe" "$image" "$scratch/wsclient" "$KEEPER" "$BRIDGE" --corpus
```

Both the unchanged compatibility lock and Keeper `556e4ab` with bridge
`a00876a` returned the same 26 results. For 12 Responses fixtures, HTTP
receives the original bytes and WS adds `response.create`. The origin must
receive the original body with only `stream:true` appended on WS. `chat` and
`signature` are HTTP passthrough controls on their own endpoints. Each of 15
accepted requests produced exactly one byte-checked POST. Malformed escapes,
hex, controls, truncation and skeleton syntax gave ten 400s without a POST.
An invalid UTF-8 byte inside a string passed the HTTP `json.Valid`-compatible
parser but closed the WS text connection with 1007 before forwarding. Both
transports preserved escaped lone surrogates. These are observed parser
semantics, not a blanket rule for every upstream.

`file`, `data-url`, `affinity-numbers-duplicates`, `inline` and `deep` are
parser inputs, not complete API requests. This wire check does not wrap them
in invented envelopes or claim to test Tier A placement, admission at 64 MiB,
production inference, or the full ladder.
