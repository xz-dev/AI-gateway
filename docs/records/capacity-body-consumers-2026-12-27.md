# Body consumers under spooling — 2026-12-27 UTC

These are diagnostic overlays on fresh source archives. No gateway policy, account, upstream config, compatibility lock or running image changed.

## Sub2API: when neither checker needs the body

The API-key Responses handler at `5c5204faf14b4097db5b9fa8063ab55a39adb6ec` ran with the earlier experimental whole-value ingest and incremental audit fixture. The old fixture compared the post-rewrite body to the initial skeleton **before** deciding whether either checker needed it. An ordinary agent context rewrite hit that assertion once. `recoverResponsesPanic` caught the panic and `ensureForwardErrorResponse` produced 502. The test observed zero checker and origin calls, a closed file and zero outstanding credits. This failure belongs to the test overlay, not production.

The candidate evaluates the same two checker decisions first. It skips the fixture's equality assertion only on the no-reader branch. It does not remove the original ingest hash. Nine no-reader requests each completed with HTTP 200, one ingest, one exact origin body and zero checker calls. During `runSecurityAudit` the test counted zero spool reads, `Charge.Add` calls, redactions and audit bytes. Each file closed and the meter drained. Eight requests combined literal or escaped data, first or last image and declared length or simulated chunked transfer. The ninth required the normalized agent context, not the original bytes. Two legacy denial comparisons and one forbidden-word Prompt Guard control passed separately.

This does not establish equivalence for enabled checks after a rewrite, owner lifetime, real chunked transport, scheduler selection or production memory. The initial candidate passed all 12 cases. A follow-up run with an extra assertion counter confirmed the baseline failure; the corresponding candidate rebuild was stopped at the memory floor. The OAuth metadata equality probe did not produce a test event.

## CPA: compression and rereads

At `6c19ca641ccebb0318d0427b4dd71a0b4d8b389e`, `signAnthropicMessagesBodySpliced` computes the signature over restored input. The optional Claude gzip helper instead wrote its `body` argument, a skeleton, into a replacement request. The test used the exact signing functions and normalization scanner extracted from that revision, the actual bodyspool and gzip packages, a canonical blob, and 8 KiB of compressible text to cross the selection threshold. No provider request was sent.

| Run | Decoded `Body` and `GetBody` | Expected signed bytes |
| --- | ---: | ---: |
| Original helper | 8,527 each | 172,316 |
| Splice-aware diagnostic | 172,316 each, byte-identical | 172,316 |

The experiment bounded gzip output below the uncompressed length. The plain fallback stayed readable. The selection, header and short-write controls passed. A separate test exercised gzip followed by Zstd and the reverse on one spool. The original `Derive` key reused the first encoding for the second in both orders. Adding the encoding to the key passed both orders, same-encoding retries and repeated reads. **Only Zstd calls `Derive` in the original source.** Cross-codec reuse is a risk of the proposed gzip change, not evidence of a second deployed fault.

The full executor build did not complete under the resource guard. Do not infer that Claude compression is enabled in production.

### File growth under failures and retries

The first codec-aware diagnostic left a failed 65,536-byte append on disk. An anonymous file with 131,077 bytes grew to 196,613. A two-byte retry still left 196,613 bytes instead of 131,079. The segment was not published in the cache, but its bytes remained until close. Truncating the unpublished tail under the existing append lock fixed both checks. The original request and the first published segment stayed readable.

Successful appends exposed a separate limit. The design allows CPA twice the request size, including the initial spool. On one synthetic request of 262,194 bytes, the blob used 262,144 bytes. The following figures are **logical file lengths**, not allocated filesystem blocks or cgroup memory:

| Direct `Derive` calls on one spool | Final file | Budget |
| --- | ---: | ---: |
| gzip then Zstd, or the reverse | 770,360 | 524,388 |
| gzip, change the model field, gzip again | 754,144 | 524,388 |

The original test assumed both encoders shrink this input. Zstd actually wrote 262,216 bytes, 22 more than the input. The Codex send path only uses a smaller output, but `Derive` had already retained the segment. The second gzip example exceeded the budget even though each output shrank. Repeated reads reused each segment; closing twice drained the synthetic account. Its 1 MiB inline accounting step did not increase for these calls. This is not the production ingest multiplier or a live-heap measurement. The pinned `Charger.Charge` counts bytes but does not refuse under memory pressure.

A separate test held a reader open, then appended to exactly twice the original input size and tried one more byte. The previous diagnostic wrote the extra byte. A per-file write check refused it before writing, returned a request-scoped 507 and rolled back the incomplete segment on three attempts. The held reader, same-key replay, prior segments and original input remained valid. A subsequent exact-boundary append succeeded. Seven named test events passed, including both codec orders and the disk-floor control. This does not prove that one live route mixes encoders, that the complete executor propagates every refusal, or that the deployment's disk and memory admission requirements are met. No CPA candidate was promoted.
