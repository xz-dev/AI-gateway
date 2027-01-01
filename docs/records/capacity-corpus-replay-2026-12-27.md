# Small-body capacity replay — 2026-12-27

This was a synthetic offline check. No deployment, release-lock change, full ladder, provider call, database or account provisioning was involved.

## HTTP and WebSocket boundary

Gateway `cc87196` adds [`keeper_bridge.py --corpus`](../../ci/large-request/contract/README.md#keeper-and-bridge-wire-control). The PR lock and the clean static `556e4ab` Keeper / `a00876a` bridge pair gave identical outcomes, case by case. Each rootless Podman run used loopback only, no host port, no image pull, no container log driver and a read-only ledger on the bridge. The test asserts the body bytes and length or chunk framing at the origin. It does not inspect production traffic.

| Transport | Accepted, one POST | Invalid JSON, no POST | Invalid WS text, no POST |
| --- | ---: | ---: | ---: |
| HTTP | 9 | 5 | — |
| WS | 6 | 5 | 1 (close 1007) |

The 14 HTTP samples include two native passthrough controls. The other 12 are Responses requests, also tested as WS frames. The default candidate expansion and 8,191–8,193 item controls passed separately. Rejected syntactic JSON did not become a successful empty response. Go's JSON validity check accepts an invalid UTF-8 byte within a string. The WS text protocol rejects that byte before JSON processing; a bare close is accepted **only** in this case and only with code 1007.

## Component parser and splice controls

The five shapes without an API envelope (`file`, `data-url`, `affinity-numbers-duplicates`, `inline`, `deep`) were tested here, not sent as invented Responses requests. Temporary tests in isolated source archives decoded the 19 [`corpus.py --emit`](../../ci/large-request/contract/corpus.py) bodies once. The tests used the actual ingest and splice code, with a 65,536-byte threshold and input chunks of 1, 7 and 65,536 bytes. Each compared parser acceptance to its **own** baseline and replayed the splice twice, checking byte lengths. These are source tests, not proof of integration with every production executor.

| Source | Input accepted by parser | Rejected | Expected placement on the 10 differential fixtures |
| --- | ---: | ---: | ---: |
| CPA `6c19ca641c` | 14 | 5 | **9/10** |
| Sub2API `5c5204fa` | 14 | 5 | **9/10** |
| AISIX `e26168b32a` | 10 | 9 | 10/10 |

No acceptance or splice byte discrepancy was observed against the corresponding legacy parser. The five common rejections were `escape`, `hex`, `control`, `truncated` and `invalid-skeleton`. Serde also rejected `utf8`, `high`, `low` and `deep`. Those differences predate spooling. Counting a blob in `invalid-skeleton` is not evidence of acceptance: JSON validation still rejected the skeleton.

- **CPA:** `internal/bodyspool.Ingest`, the package's JSON validity check and `Spool.Reader` compared raw bytes. The existing translator, allowed-key, noncanonical, collision, unresolved marker and redaction tests passed.
- **Sub2API:** `backend/internal/pkg/bodyspool.Ingest` used the default 64-byte retained prefix. The tests compared gjson and Go JSON validity, `Spool.Reader`, `sjson` model replacement on valid objects, and Go `UseNumber` decode/marshal on accepted values. Existing nonce, collision, malformed marker, redaction, hash and inline-limit tests passed.
- **AISIX:** `aisix-proxy`'s `Tokenizer`, `ingest_with` and `spliced` compared the actual serialized `serde_json::Value` with and without a spool. Rust 1.94.1, locked offline package build, disk-backed test directory. All eight focused skeleton tests passed, including the temporary shared-corpus test, mutated inputs, marker and redaction controls. Whole-workspace offline metadata needed an uncached WebAssembly package; the Linux proxy test target resolved without it. No dependency or lockfile was changed.

## Why a reader-only fix cannot preserve the wire contract

An offline caller check on the same Go revisions used a synthetic Responses `input_image` with a data URL, 16,384 `QUJD` blocks and a final `QUJD` or `QUJ\u0044`. Both suffixes decode to the same string. Only model selection changed. No production endpoint was contacted.

- **Sub2API.** `internal/service/openai_gateway_forward.go` first tries `openAIRequestView.ApplyPatches` and may rebuild a decoded request using `marshalOpenAIUpstreamJSON`. The latter uses `SetEscapeHTML(false)`. With a canonical spooled image and sorted keys, the model patch and both Go encoding modes produced identical skeleton bytes. With the escaped source, the raw patch retained five extra bytes; the upstream encoder emitted the decoded `D`. Separately, `<&>` cost 15 extra bytes under default Go HTML escaping compared to the upstream encoder. The existing marker alone cannot tell these three cases apart. On the canonical control, `newOpenAIUpstreamBodyRequest` matched the full body and length on both initial read and `GetBody`.
- **CPA.** `sdk/translator.TranslateRequest` from Responses to Codex retained the five extra bytes. Claude and OpenAI produced the same bytes for both spellings. A direct `ojson.SetBytes` model replacement retained the escape. All three canonical controls reproduced the original translation after splicing. The existing `TestTranslatorsCommuteWithSpool` also passed with `BODYSPOOL_BODY` set to the raw `escapes-unicode` fixture, but all three translations used **zero** blobs. A successful comparison there does not prove placement.

### Boundaries for a follow-up patch

| Boundary | CPA | Sub2API |
| --- | --- | --- |
| Ingest | `sdk/api/handlers/request_body_spool.go` obtains lease, applies inline limit and calls `bodyspool.Ingest`. | `internal/handler/body_spool.go` precharges buffers, checks leases and charges growth. Zero blobs means the file closes and no spool reaches the builder. |
| Length and replay | `internal/bodyspool/request.go` uses `SplicedSize` and `NewHTTPRequest` with replayable `GetBody`. `derived.go` caches compressed output by skeleton, so different wire views must not alias. | `internal/service/openai_body_spool.go` uses `Reader` for logical size, initial body and replay. `applyMappedGPT55LiteCompatibility` can edit the body again. |
| Other byte consumers | `SplicedPartDigest`, `SplicedFingerprint`, Codex WS and Zstd, and Claude signing must see the bytes expected by each consumer. | `WriteExpanded` currently assumes decoded and raw blob bytes are identical. Content seeds and session hashes can consume decoded text or JSON fragments. |
| Guards and logs | `Spool.Redact` masks live marker nonces, not ordinary inline text. At this revision `Charger.Charge` accounts for release but does **not** implement cgroup admission. | `auditBodyForSpool` can return 422 under legacy moderation with a spool; adding blobs can therefore change acceptance. Keep the guard and charge for redaction and audit lifetime. |

Local controls passed for CPA's three send points, compression, signing, WS, request decoding, translator/session parity, accounting and skeleton logging. Sub2API controls passed for hash/seed, replay, internal-only tickets, unresolved-marker refusal, Chat egress, concurrent charges and audit lifetime. These tests do not establish that arbitrary inline media is redacted in production.

A candidate must distinguish original JSON, decoded text and the actual encoder output **before** sizing, hashing, signing or caching them. It must also preserve rejection, charging, redaction and cleanup. Neither a global re-encode nor removing `canonicalByte`/`demote` meets those conditions. Resolving this requires a coordinated change to the two forks' explicit inline contracts, not a new proxy limit or a client retry.

### Legacy moderation compatibility (isolated handler check)

Sub2API `5c5204fa`, real `OpenAIGatewayHandler.Responses`, synthetic API-key and OAuth accounts, loopback moderation double and counting upstream. The two single-image fixtures decode to the same 200 KiB base64 string. The mixed fixture also has a second, already spoolable image. Each of the eight cases below ran for both account types (16/16). No live settings, request bodies or logs were read.

| Spool | Legacy risk control | Image | Status | Moderation calls | Origin calls |
| --- | --- | --- | ---: | ---: | ---: |
| On | In scope | Canonical | 422 | 0 | 0 |
| On | In scope | Escaped only | 200 | 1 | 1 |
| On | In scope | Mixed | 422 | 0 | 0 |
| On | Off | Each of the three | 200 | 0 | 1 |
| Off | In scope | Either single image | 200 | 1 | 1 |

`ModeratesRequest` requires a runtime snapshot with risk control on, moderation enabled, mode not off, and matching group and model. `auditBodyForSpool` refuses an applicable request with an existing spool before invoking the legacy checker (`spooled_media_moderation_unsupported`). A global switch alone does not establish impact. The new compatibility risk is the **first** externalized value in a previously inline request. An already spooled sibling already triggers the refusal. A 200 here means the synthetic moderation service allowed the input, not that moderation was skipped. The separate text prompt guard's existing allow/block and placeholder tests also passed. Do not disable either check.

**Separate read-only deployment check, 2026-12-27 00:05:36 UTC:** the approved host-loopback settings endpoint reported `risk_control_enabled=false` on the healthy pinned Sub2API image. `setting_public.go` and `ContentModerationService.refreshRuntimeSnapshot` both read `SettingKeyRiskControlEnabled`. With that setting off, `ModeratesRequest` does not select the legacy checker for any model or group. This is a configuration snapshot, not historical traffic evidence or a statement about other security checks. There was no reason to request detailed admin configuration, key status or logs. No settings changed. This removes the need for a production moderation exception at the observed configuration, not the obligation to preserve behavior for installations where it is on.

## Escape position control

**Reject the sparse-run approach for rollout.** Gateway `3fd9572` adds a separate Go probe. Each `image_url` has 65,537 decoded `A` characters and occupies 65,558 bytes including the JSON envelope. Only the position of `\u0041` changes. With no inline limit, check placement, length, two reads and parser parity. Then repeat with a test-only 65,536-byte budget. The original 19 fixtures and their placement assertions still apply.

| Disposable archive | Corpus | Equal-length budget controls | Escape first / middle / last |
| --- | ---: | ---: | --- |
| CPA `6c19ca641c` or Sub2API `5c5204fa`, unchanged | 18/19 each | 1/2 each | fail / fail / fail |
| Same archives with their respective sparse-run experiments enabled in the adapters | 19/19 each | 2/2 each | pass / **fail** / pass |

In the middle case, two 32 KiB runs flank one escape. Neither run reaches T. Both experiments kept all 65,558 bytes inline, returned zero blobs, then refused the budgeted input. A per-run threshold is not a per-value threshold. Lowering T is not a fix. This is not evidence of a production 413 or the decoder 503.

### Checks on the experimental copies only

- CPA: the first sparse implementation matched 15 translator outputs but changed all five derived session IDs. Passing literal spans through the existing hash writer restored the original escaping semantics. Independent review found further differences: escaping the initial `d` of a data URL changed Claude output, edge spaces changed object-form identity, and a literal marker-like prefix hid a later live marker from fingerprint lookup. All reproduced. Keeping delimiters and spaces visible and continuing lookup past unrelated prefixes restored parity on seven edge cases, including a split Unicode escape. The placement option was off by default, but the fingerprint changes were unconditional in this copy.
- A generated 32 MiB run followed by one escape produced a 73-byte CPA skeleton, with 418,792 bytes of allocations measured during one ingest. This is not a cgroup peak. A separate test-only overlay enabled the temporary handler and used escaped fixtures for the three HTTP executors, Codex WS, compression, signing, H2 replay, 413 and log checks. Eight top-level tests passed. The log checks cover the bulk run and nonce, not every inline byte.
- Sub2API: package tests checked raw patches, both Go HTML modes, decoded expansion, repeated reads and malformed input. A separate service-only overlay exported the private option for tests. Five checks passed, including both session hashes, request building with raw and rebuilt JSON, exact length and `GetBody`, and internal-only ticket forwarding. The first builder harness passed a nil charge callback and panicked. The corrected harness used `RequestConversionCharger` and checked refusal and invocation count. This was not an admission test. The overlay does not compile with the private-field package probes; these were separate builds.
- With `umask 077` the original Sub2API directory test created a valid 0700 directory instead of the intended invalid 0755. The clean pin reproduced the fixture failure. Explicitly setting 0755 in the isolated test passed three times each with 022 and 077. The ZFS page-cache test skipped. No runtime permission check changed.

Fresh archive replays reproduced the table and the separate send-path controls. No fork release, switch, lock, route or moderation setting changed. A first blob on a previously inline request still needs the [legacy moderation check](#legacy-moderation-compatibility-isolated-handler-check). Whole-value placement, dense escapes, all-route parity, admission and full capacity acceptance remain open.

## Whole-value encoding and session identity

Two separate offline experiments used the same Go pins. Neither ran production ingress or changed the parser, deployment settings or release lock.

**A marker alone cannot identify every reader.** A synthetic marker with escapes and an HTML-sensitive character replaced the data after a literal data URL header. An in-memory oracle computed possible encodings, selected by the transformed marker, and compared restored output to the actual full-input transformation. The five shapes covered a single middle escape, dense escapes, HTML/control/Unicode, lone surrogates and invalid UTF-8. This was not a streaming implementation.

- CPA matched 15/15: Codex retained raw bytes, while Claude and OpenAI matched the `ojson.Doc` view. The plain marker control was ambiguous in all 15 cases.
- Sub2API matched 29/35. The same marker decoded identically in gjson and Go JSON, but gjson preserved an invalid byte where Go JSON emitted U+FFFD. Giving the oracle the decoder identity restored that case (30/35). All five direct string `input` seeds still differed. Four escaped cases changed the seed branch. The fifth contained an unescaped invalid byte: only the gjson probe had been told which decoder to use, so the seed oracle still substituted U+FFFD. Array seeds matched. This does not select a marker format or prove arbitrary decoder parity.

**The decision precedes expansion.** In `backend/internal/service/openai_derived_key_budget.go`, `stringValue` takes an escape-free string directly. An escaped value above 32 KiB instead makes `writeContentSeedString` in `openai_content_session_seed.go` emit `raw:` and the original quoted JSON. A short marker takes the decoded branch. Replacing bytes later in `WriteExpanded` cannot restore that earlier decision.

A second test constructed a single anonymous file range, not an `Ingest` result. It compared the seed bytes, `GenerateSessionHash` and the legacy hash against the original body, with two reads per case. Seven data URL shapes ran as both direct string and array content. Four string cases (middle, dense, lone surrogate and mixed invalid byte plus escape) changed all three outputs. The unescaped invalid byte alone stayed intact through the positional reader, unlike the first oracle's Go-string view. Passing the original length and escape information to the seed decision restored **14/14**. A clean archive reproduced 10/14 before and 14/14 after. Six separate `unit` controls passed. Only the test fixture supplied this metadata. The build tag isolated the fixture constructor and test, not the blob layout or decision logic.

**Expanded control: 18/20, not a release pass.** An additional test overlay covered literal ASCII space, literal U+3000 and escaped `\u0020` at the end of the media in both input forms. The first build timed out without a test result. A bounded run with debug symbols stripped completed. Both literal-space direct inputs reproduced equal untrimmed seed bytes but **different current and legacy hashes**. `seedHashWriter.WriteString` trims trailing whitespace before marker expansion. A final marker hid the whitespace. The escaped-space case used quoted raw JSON. All three array cases passed. The isolated pair is not a production fix. Actual ingest, multiple ranges, other key consumers, malformed marker handling, charged memory and audit remain unverified.

### Raw data URL trial through Ingest

A separate, opt-in experiment on Sub2API `5c5204fa` passed a restricted set of literal PNG data URLs through the real `bodyspool.Ingest` entry point with a test-only scanner. This was not the normal HTTP handler. It retained a 64-byte prefix, recorded escapes and deferred trailing whitespace as a file range. Raw replay still included the suffix. The hash writer omitted it only at the end of the seed and read it back if more non-space input followed.

- The 24 string and array cases each exceeded a test-only 65,536-byte inline budget before externalization. Each produced one range and a skeleton below 512 bytes. Two exact replays, normalized seed bytes and both hashes matched. Disabling only suffix deferral caused three failures: ASCII space, U+3000 and a long mixed tail in direct string input.
- Adding a canonical URL outside the seed exposed another defect. Placing it first caused an inline refusal. Placing it last changed the seed and both hashes. Attaching the suffix to the resolved range instead of assuming index zero restored both orders. A clean replay passed all 26 controlled cases and 53 test events across 12 focused top-level checks.
- The old preconstructed fixture still lacks suffix metadata and remains 18/20. With the new trial enabled, the unchanged strict Go assertions still fail `escapes-unicode`, `InlineBudget/escaped` and all three escape positions on bare `image_url`. A tagged helper does not isolate all changes to the spool and hash writer. **Do not enable this experiment.** It does not implement general validation, per-encoder output, audit compatibility or production admission.

## Whole-value streaming trials (offline only)

These were separate disposable archives of the same two Go pins. The original pins still fail the [strict probes](../../ci/large-request/contract/README.md#strict-parser-probes). The test adapters enabled the trials without changing any shared assertion. Both trials passed 19 corpus cases, two equal-length budget controls and three escape positions. Neither trial is integrated into a production handler.

### Sub2API: placement, encoding and affinity

Gateway `95e89d8` adds `TestGatewayMixedViews`. The unchanged pin externalized neither of the two media ranges. The trial externalized `image_url` and `source.data` but left identical `text` inline. With input chunks of 1, 7 and 65,536 bytes it reproduced a reordered document containing repeated raw and re-encoded ranges. Length and bytes matched even when two other readers ran while the first reader was paused.

The first whole-value implementation passed the original five failures and eight additional encoding cases. Independent review still found four decoded-string failures at chunk boundaries and one `json.RawMessage` refusal. gjson v1.18.0 consumes a following Unicode escape after **either** surrogate, even for an invalid pair. Go JSON combines only valid pairs. The trial now cuts chunks according to the decoder and treats HTML-escaped `RawMessage` separately from a decoded and marshalled string. The Go-decoded control requires an explicit decoder choice. Identical decoded marker text does not select a decoder.

- Eleven of 17 additional placement cases initially failed. The trial now recognizes escaped keys and `data:` prefixes, distinguishes objects from arrays, and retains a disk reference for `file_data` until it can check the enclosing object. All 17 passed. Duplicate type discriminators, depth beyond 64 and refusal timing when the discriminator comes last remain outside this result.
- The 26 earlier seed and sibling controls passed with the new option. The preconstructed fixture still passed only 18/20. A separate 48-case `GenerateSessionHash` differential started at 38/48. Ten headerless explicit `prompt_cache_key` cases changed **both** hashes because trailing whitespace was hidden behind a marker. Counting the gjson-decoded bytes up to the last non-space and rereading just that prefix restored 48/48. This normalization does not touch the wire body.
- **Matching hashes did not guarantee the forwarding header.** With a synthetic opted-in API-key account, the real Responses request builder initially passed 22/27. Five valid short keys followed by enough whitespace to cross T lost `session_id` despite matching both hashes. Passing a bounded expanded candidate to the existing sanitizer restored 27/27. The test checked the 255/256-byte boundary, internal controls, invalid UTF-8, both session header spellings, length, body and `GetBody`. No request was sent. Five additional service controls passed. An initial combined `unit,seedfixture` build timed out before test output. The clean service replay used `seedfixture` and stripped debug symbols, not the full unit suite.

The clean package run passed 108 race-test events across 32 top-level tests. A simulated meter refused before the next charge crossed the 32 MiB margin and released its counter. For 1,056,016 and 8,448,016 wire bytes, the skeleton was 79 bytes and cumulative ingest allocations were 366,120 and 367,816 bytes. Sizing plus reading the encoded output allocated 2,680,176 and 20,261,872 bytes cumulatively. This is allocation traffic, **not** a live-heap peak or proof that the charge covers it.

### CPA: upstream bytes and session identity

The CPA opt-in applied only to direct `image_url` strings without a literal `data:` prefix. It did not change translators. The trial retained the raw byte threshold. It does not settle raw versus decoded threshold semantics.

| Check | First result | After the isolated repair |
| --- | --- | --- |
| Translate the three escape positions to Codex, Claude and OpenAI | 3/9. Only Codex kept the original escape. The other six replays were five bytes too long. | 9/9 with separate raw and `ojson.Doc` streams. |
| Compare derived IDs and turn fingerprints for eight shapes | Six IDs differed although turn fingerprints matched. | 8/8 after streaming through the existing identity canonicalizer. |
| Compare sampled bytes, length and digest | Doc used raw offsets. Reusing the same fragment with a different sample limit also returned the wrong sample. | Both forms passed after sampling the serialized stream and including the limit in the cache key. |
| Compare actual Claude and OpenAI canonical turns and fingerprints after translation | 2/6. Converting 11,000 or 13,000 escaped `A` values shrank each part below 16 KiB. The small-part path normalized the marker itself. Both 17,000 controls passed. | 6/6 after supplying the bounded expanded fragment to the original small-part path. |

A fresh archive passed the full `internal/bodyspool` and `sdk/cliproxy/session` packages (114 and 255 pass events, no skips), focused race tests, vet and a stripped server build. An earlier build timeout was not counted as a pass. The binary was not started.

**Do not ship either experiment.** The private replay set retains the staged failures and the exact test-only wiring. Some identity and marker changes are not isolated by the test option. The trials do not prove general CPA placement, all identity or logging paths, compressed or signed sends, retry dispatch, admission, lease cleanup, live affinity or legacy moderation compatibility. No policy, pin, limit or release lock changed.

## Extended CPA and moderation gates

The next experiment used the same pinned sources and separate disposable copies. It did not change either production fork. **Two gates failed in this version:** long data URL headers in CPA and moderation equivalence in Sub2API. The [follow-up](#bounded-follow-up) addresses the tested examples only.

### CPA nested and data URL controls

The earlier direct-string option failed 20 of 25 new checks. Nineteen had the wrong placement. One hid the escaped `data:` scheme from the Claude translator. A separate opt-in recognized escaped names, preserved the raw data URL header and externalized the payload. One nested URL with edge spaces still changed the derived ID. Unlike the direct-string path, object-form identity trims the decoded edges. Scanning those bounds and rereading the selected range only for identity restored parity without trimming the outbound body.

The first version still lost the Claude image when the comma ended a 257-byte or 1,049-byte header. It also misplaced three file cases. The next version kept a visible header within the pending scan window and delayed the `file_data` decision until the object closed. A file discriminator can follow the file. The trial charged the restored inline bytes before growing the skeleton. This is not proof of refusal timing or of a cgroup peak.

- 22 direct and nested shapes passed placement, two raw reads, both budget modes, derived ID, input turn fingerprints and two reads of each Codex, Claude and OpenAI translation with exact lengths. Nine other path controls and ten file/header controls passed. These include escaped delimiters and long whitespace runs. The package and session runs had 158 and 255 pass events. Focused race and vet checks passed.
- A separate test-only handler and executor overlay used escaped data URLs and `source.data`. Seven of eight top-level tests failed under the prior bare-only option. All eight passed under the expanded option (21 pass events). They covered the three HTTP send points, Zstd and `GetBody`, CCH signing, Codex WS, H2 reset replay, single-attempt 413, log redaction and decoding. These are bounded synthetic controls, not proof of every exposure, retry or signing path.

**Separate failing gate: 4/9.** Move the last comma to the end of a header of T−1, T or T+1 bytes. Repeat with no inline budget, a test-only 64 KiB budget and a 16 MiB budget. The first two inputs produce skeletons of 65,699 and 65,700 bytes. The third leaves all 131,188 bytes inline: no payload range. The three translations still match on accepted inputs. All three inputs exceed the small test budget. The 16 MiB case at T+1 fails placement, not admission. Hiding the delimiter can discard an image. Retaining arbitrarily long metadata inline does not meet the bounded placement requirement either. Keep this failure separate from the earlier passing suite.

### Sub2API: storage changes can change moderation

The real Responses handler used a test hook around `Ingest` options, a loopback moderation double and an in-memory counting origin. It ran the same four request shapes with API-key and OAuth accounts, three moderation modes and three storage modes (off, prior placement, trial placement). Audit code and policy were unchanged. All 72 observations matched the measured behavior. A separate equality check failed **8 of 24** comparisons between prior and trial placement.

| Input | Ranges before / trial | Scoped allow: before / trial | Scoped deny: before / trial |
| --- | --- | --- | --- |
| Canonical image | 1 / 1 | 422 / 422 | 422 / 422 |
| Escaped image only | 0 / 1 | 200 / 422 | 403 / 422 |
| Both images | 1 / 2 | 422 / 422 | 422 / 422 |
| Sole canonical `file_data` in a function schema example, not an input file | 1 / 0 | 422 / 200 | 422 / 403 |

The last row **still underwent moderation** in the trial. Each moderation call received input equivalent to the unspooled control. Checked allows reached the origin once. Denies never reached it. Every 422 had zero moderation and origin calls. All 24 moderation-off cases had zero checks and one origin call. The synthetic charges returned to zero. The original legacy refusal and two prompt-guard controls passed separately.

`auditBodyForSpool` returns the body early when no spool remains. When a spool exists and legacy moderation applies, it refuses before inspecting content. A compatibility design must therefore account for both the first and the last externalized values. It must preserve the previous refusal and inspection decisions, provide the equivalent moderation input within the existing memory and lifetime charges, and keep the original guards. The experiment does not establish that this is possible at the limits. The earlier production setting snapshot is not an exemption. No moderation change or deployment followed.

## Bounded follow-up

### Two ranges for one CPA URL

The unchanged T−1/T/T+1 gate reproduced 4/9 before the change. The follow-up kept the scheme, media type and `;base64,` separator visible. It assigned two fixed-width references to one blob index: one for the long ASCII parameter list and one for the payload. All nine cases then produced 245-byte skeletons. A separate Chat and Responses test checked both references, the stored byte count, three input chunk sizes, three translations, exact sizes, rereads, derived IDs, turn fingerprints, redaction and rejection of damaged references. The trial is limited to a literal scheme, a short canonical media type, canonical parameter bytes and a literal separator. It does not resolve every valid header spelling.

A clean replay passed 171 body-spool events, the focused race tests, vet and the separate 21 send-path events. The first session run passed 254 events but failed `TestHasExplicitSessionDoesNotRescanLargePayload` (749,870 ns/op versus 22,122 for one lookup). Three isolated repeats and a subsequent full session run passed (255 events). The benchmark and limit were unchanged. The cause of that timing variation is unknown.

### Escaped CPA header delimiters

The next private trial preserved the original spelling of the scheme and `;base64,` separator. It buffered at most 48 raw bytes for the separator. One index still held the parameters and payload. No translator changed.

A fresh reconstruction used CPA `6c19ca64`, the `95e89d8` probes and the preceding range trial. The new test combined five escape patterns, three raw header lengths (65,535–65,537 bytes including the comma) and Chat or Responses input. All 30 initially returned `request_too_large` under the **test-only** 65,536-byte inline budget. All 30 passed after the change. The original nine literal cases still passed. Each new case checked three input chunk sizes, raw replay, Codex, Claude and OpenAI translations, exact lengths, two reads, IDs, fingerprints, default demotion, damaged references and redaction. Chat to OpenAI can be a pass-through.

Independent replay passed 217 body-spool and 255 session test events, 59 focused race events and `go vet`. The trial still requires a short canonical media type, a literal first semicolon and canonical parameter bytes. It does not establish arbitrary URL support, a live send or a memory bound.

### A separate, charged audit view

Two **test-only** Sub2API overlays compared the original audit input with the new storage representation. Both used one anonymous raw file. They charged separately before constructing the second view, read it without writing another file, and released the charges and file on exit. Both passed 24 old-versus-trial comparisons, eight prompt checks and two refusal checks. Neither modifies the moderation policy.

The earlier 72-row observation test is not deterministic for the unspooled mixed-image arm. A repeat mismatched three comparisons: `limitContentModerationImages` randomly selects an image when the input exceeds its image count. The earlier single pass does not establish deterministic image selection. In the new equivalence checks, both compared storage modes refuse scoped mixed media before that selection. Where moderation ran, the test compared the actual input, decision, call counts and origin calls.

**Admission counterexample.** A 16,777,370-byte escaped image and equally sized plain text distinguished the designs. Each row below is a synthetic API-key request. No ticket was required. A 200 means one call to the in-memory origin. Every refusal made zero origin calls.

| Input and legacy scope | Original | Whole only | Original scan first | Whole first, audit view on demand |
| --- | ---: | ---: | ---: | ---: |
| Image, off | 413 | 200 | 413 | 200 |
| Image, model excluded | 413 | 200 | 413 | 200 |
| Image, in scope | 413 | 422 | 413 | 413 |
| Text, each scope | 413 | 413 | 413 | 413 |

The old-first trial passed 16/18 admission assertions: it kept the original inline-limit defect even without an applicable checker. Selecting whole-value storage first passed the same 18/18. The prior view was needed only when a checker would read the input. **The trade-off remains:** the scoped 413 now occurs after the full eligible image was read. A second reservation can also cause a named 503 under tight headroom. Both refusal controls checked zero moderation and origin calls and charge release. Pre-audit body rewrites are excluded by a fixture assertion. This is not an integrated handler patch, a cgroup measurement, a decision to change refusal semantics or permission to deploy.

## Matched memory refusals on Sub2API

An offline differential compared the unmodified `5c5204fa` handler with two disposable test overlays. Each ran 80 cases. The synthetic API-key requests were exactly 2,097,152 bytes and differed only in one escaped `A` and compensating whitespace outside the JSON object. Both readers returned at most 8,192 bytes per read. The test set either a known length or chunked request state. It used a fake 320 MiB cgroup ceiling and varied the starting working set, with no other outstanding charge. The table gives **remaining room after the 32 MiB margin**. These are charge counters, not resident or cgroup peak measurements.

Minimum room in bytes to avoid `503 insufficient_memory` when legacy moderation applies:

| Framing and image | Original | Deferred prior view | Incremental prior view |
| --- | ---: | ---: | ---: |
| Known, canonical | 16,809,984 | 33,619,968 | 17,399,808 |
| Known, escaped | 16,809,984 | 33,619,968 | 33,619,968 |
| Chunked, canonical | 589,824 | 1,179,648 | 1,179,648 |
| Chunked, escaped | 16,809,984 | 17,399,808 | 17,399,808 |

The test checked one byte below and exactly at each boundary. For each row, the interval from the original minimum (inclusive) to the trial minimum (exclusive) is a new 503 window. Above it the canonical control still returned the prior 422, not 200. The escaped allow case called moderation and the origin once each. With moderation off there was no new 503 window. Chunked escaped media needed 589,824 bytes instead of 16,809,984. Every 503 had zero moderation and origin calls. Each case closed any spool file and released its outstanding charges.

At one byte below its minimum, the original known-length request failed before reading anything. Original chunked canonical and escaped requests read 73,728 and 2,097,152 bytes respectively. At one byte below each **scoped trial** minimum the handler had already read 2,097,152 bytes. In table order, the incremental trial's peak charges on those failures were 17,367,040, 33,587,200, 1,146,880 and 17,367,040 bytes. An incremental refusal reports the next required step, not a prediction of the eventual whole charge.

The deferred trial repeated both the known-length prepayment and capacity allocation for the second view. The incremental trial used the existing growth path for that view only: no size hint, 32 KiB read buffer and the first 4 KiB granule prepaid at the unchanged factor of eight. It charged additional granules before growth. The original 24 equivalence, 18 admission, eight prompt and two refusal checks passed unchanged. This removed 16,220,160 bytes of reservation for the known canonical sample. It did **not** remove the cost of the prior inline representation of an escaped image. No production limit, checker or charging policy changed.

## Sub2API heap coverage and admission are separate gates

**The combined trial passed the sampled heap checks but still rejected requests the original admitted.** At 16,809,984 bytes of available room after the margin, the original known-length escaped image got 200 with one check and one origin call. The canonical image got the required 422 with no calls. The combined trial read all 2,097,152 bytes in both cases, then returned 503 with `limit_bytes` 16,875,520 and no calls. That number is the next reservation step. The escaped image still needed 33,619,968 bytes to avoid a memory refusal.

Four private builds used the same `5c5204fa` baseline. A profile found full-size copies in the image hash, the empty-image check and video-reference recognition. The three edits hash in 4 KiB chunks, avoid full decoding when decoded ASCII proves the payload is nonempty, and borrow the input only during the synchronous video scan. Only the returned ID is cloned. The edits did not change charges. The independent service checks included 440 comparisons with the original empty-image predicate and a separate check that mutating the input cannot change the returned ID.

Each build ran two rounds of eight cases: canonical or escaped image, known or unknown length, legacy check in or out of scope. A separate loopback process checked the exact moderation POST. The primary measurement used `measureChargeCover` with 1 ms and stage-boundary samples. `measurePeakHeap` measured a second request. The warmup and both measurements used different equal-length texts to avoid a clean-cache hit. A fourth request verified the cache hit. Each peak had to fit its **own** charge without slack. Only cumulative allocation used the existing 65,536-byte test allowance.

| Build | Cumulative failures | Primary peak above final charge | Excess at zero observed charge | Excess at positive charge | Repeat peak above charge | Failed cases / 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 4 | 4 | 1 | 4 | 4 | 4 |
| Original + three edits | 0 | 0 | 1 | 0 | 0 | 1 |
| Incremental audit view | 2 | 2 | 0 | 2 | 2 | 2 |
| Incremental audit view + three edits | 0 | 0 | 0 | 0 | 0 | 0 |

Failures overlap. Both original framings exceeded the charge for scoped escaped images. With the incremental audit view, both scoped escaped chunked runs exceeded it during audit, then reached 124,640 and 129,128 bytes of excess. Against 17,399,808 bytes charged, cumulative allocation was 17,819,264 and 17,823,584 bytes. Independent repeat peaks were 17,562,704 and 17,485,656. With the three edits, the same rows allocated 13,637,808 and 13,682,648 bytes. Primary peaks were 13,348,768 and 13,374,720, and repeats were 15,409,112 and 15,478,056. One combined canonical chunked case with risk off allocated 599,120 bytes cumulatively against 589,824 charged. It passed only the cumulative allowance, not a relaxed peak check.

The original and three-edit-only builds also recorded 560 and 112 bytes of growth respectively at zero observed charge. Earlier hash-only and three-edit-only runs saw 4,256 and 448 bytes. No-request controls showed positive growth in 28 of 192 measurements, up to 6,608 bytes. This does not identify the source of a particular sample. Nothing was subtracted or waived. Go heap-object samples include unswept objects and can miss short peaks. They are not RSS or cgroup working-set measurements.

All four builds matched on 48 forwarded lengths and digests per build. Each validated 12 checker POSTs. The combined trial passed the separate 24 equivalence, 18 admission, eight prompt and two refusal checks. In the 640 matched budget cases, each pair with and without the three edits gave identical results, including read counts, release and closed-file checks. Per 80-case round the original had 32 memory refusals and the incremental trial had 38. These are deliberately chosen boundary cases, **not** production rates. The additional refusal windows, late scoped 413, pre-audit rewrites, concurrent accounting and full-route coverage remain open. No product, limit, policy or lock changed.

An attribution probe for the first successful meter reservation did not produce calibration data. Two 100-second windows expired during compilation. A separate 320-second window produced a test binary but no Go test events or checker calls. A binary alone does not establish execution. The zero-charge observations remain unexplained.

### Account selection can require another body copy

A six-case test on `5c5204fa` isolated `deferAccountModerationIfNeeded` and `checkSelectedAccountModeration`. An unrelated excluded account caused the service to defer inspection until account selection. The selected synthetic account remained in scope. The fake meter already held 16,809,984 bytes for a 2 MiB escaped image.

| Inspection input | Extra room | Decision before selection | Held bytes | Checker calls after selection |
| --- | ---: | --- | ---: | ---: |
| Same preread slice | 0, 2,097,151 or 2,097,152 | Borrow | 16,809,984 | 1 each |
| Equal bytes at another address | 0 or 2,097,151 | 503 `insufficient_memory`, needs 18,907,136 | 16,809,984 | 0 (no pending check) |
| Equal bytes at another address | 2,097,152 | Charge and clone | 18,907,136 | 1 |

A fresh independent replay passed all six cases. Each accepted check sent the text and decoded image to the loopback checker. A second selection reused the verdict. Release cleared every pending body and returned outstanding charges to zero. These are function decisions, not wire responses. No origin ran. The earlier incremental handler already refused at the prior-view reservation, **before** this gate. The two measurements must not be added as if observed in one request.

Removing the replay buffer alone cannot establish the original admission boundary. Borrowing requires the same starting address and length as the immutable preread body. The externalized skeleton and raw audit input differ. Also, `checkSync` can share a moderation call that outlives caller cancellation. Any buffer reuse needs evidence that the previous owner has finished and the new owner remains charged.

## Open placement discrepancy

`escapes-unicode` is valid, above threshold and on an allowed path. AISIX externalizes it. Both Go components deliberately keep it inline: CPA `internal/bodyspool/scan_string.go` checks `canonicalByte` and Sub2API `backend/internal/pkg/bodyspool/skeleton.go` calls `demote` when it encounters a noncanonical byte. This preserves existing raw and re-encoded bytes but consumes inline budget. Sub2API also stops tracking keys beyond depth 64; the deep fixture stayed inline there and spooled in CPA. The deep fixture is a parser-parity control with no required placement.

The [reproducible package probes](../../ci/large-request/contract/README.md#strict-parser-probes) assert expected placement independently from splice equivalence. Both Go revisions passed 18 of 19 cases, failing `escapes-unicode` with zero blobs instead of one. The Rust probe passed all 19. With a separate **test-only** 65,536-byte inline budget, both Go components accepted a canonical `image_url` but refused the same decoded value when its final `A` was encoded as `\u0041`. Both inputs were 65,558 bytes, padded with trailing whitespace on the plain form, and decoded to 65,537 `A` characters. This isolates the escape from both raw length and decoded length. CPA returned `request_too_large`; Sub2API returned `InlineLimitError`, mapped to 413 by `refusalFor`. This was a parser test, not an HTTP refusal at a production limit or the cause of the upload-decoder 503.

Do not remove the noncanonical check alone. A raw rewrite needs the original escapes, while a Go marshal can change escaping. The [D2 requirement](../../openspec/changes/large-request-capacity/design.md#d2-shared-pattern-skeleton--blob-spool) still calls for bounded externalization with both output forms. No threshold was lowered, and no fixture was reclassified to make this pass. Full task 4.1, route-specific hashing, actual retry/fallback dispatch, failure cleanup, and production-equivalent resource gates remain open.
