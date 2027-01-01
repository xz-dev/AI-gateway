## 1. Establish the integration baseline

See the [three-host baseline](../../../docs/records/checkpoint-baseline-2026-12-26.md). Both entry points used the existing SDKs. Four locked-host WS expansions differed from the full control by one historical tool status. This is not acceptance of the new policy.

- [x] 1.1 Identify the companion extension revision and supported Pi hosts. Record separately scoped client work and verify existing SDKs cover streaming HTTP creates and WS creates without new production packages.
- [x] 1.2 Capture synthetic full-input controls at Keeper's upstream boundary. Check item order, opaque values, tool IDs and current request settings for both plugin entry points.
- [x] 1.3 Reproduce latest-only lookup and the SSE gate with a missing latest ID, then record the baseline request count and input bytes.

## 2. Capture and select completed ancestors

See the [shared-history matrix and safety controls](../../../docs/records/checkpoint-shared-2026-12-26.md). On 0.84.2, missing SSE evidence and non-equivalent tool encodings require full fallback or an earlier verified parent.

- [x] 2.1 Preserve eligible completed assistant and tool-use checkpoints across both transports. Verify that chained turns bind the full logical history and that missing IDs, failures and cancellations cannot erase earlier candidates.
- [x] 2.2 Restrict candidates to compatible active ancestry and verified storage scope. Test forks, rollback, concurrent summaries, endpoint and credential changes, old metadata and socket-only expiry.
- [x] 2.3 Select the longest valid encoded prefix locally. Test missing, expired and malformed descendants, tie-breaking, empty suffixes, compaction and edited history without any network probes.
- [x] 2.4 Validate complete intervening turns and call/result pairs across the split. Compare the expanded history to the full control and assert zero tool executions during reconstruction.
- [x] 2.5 Separate per-turn parameters from history checks on verified endpoints. Vary model, effort, tools, tool choice, instructions, sampling, output limit and service tier independently. Verify transformed reasoning and call IDs select only an earlier compatible prefix or full input.

## 3. Share the plan across transports

- [x] 3.1 Connect both client entry points to the same selection policy. Verify explicit SSE uses one streaming POST without an upgrade and warm and cold WS send the same logical suffix.
- [x] 3.2 Preserve storage and caller intent. Test `store:false`, disabled caching, model exclusions, unknown providers, caller-owned references and incomplete local history without forcing storage or stripping required fields.
- [x] 3.3 Preserve bounded parent repair and same-response recovery precedence. Count creates for definitive rejection, uncertain delivery, cancellation, authorization errors and partial output. Verify no remote ancestor search or reset of the existing budget.
- [x] 3.4 Expose actual transport labels and selection details in `/provider-info`. Check relative distance, candidate counts, input sizes, fallback reasons, session isolation and redaction with synthetic secrets and no inference probe.

## 4. Verify the combined behavior

- [x] 4.1 Run SSE-to-SSE, SSE-to-WS, WS-to-SSE and WS-to-WS through local Keeper with synthetic upstreams. Assert identical expanded input and current settings versus full controls, one successful generation and no repeated tool effect for each hit.
- [x] 4.2 Measure a long branch with a recent hit, distant hit and complete miss. Record search cost, transmitted input bytes and request counts without claiming provider token savings.
- [x] 4.3 Run companion regressions, applicable Open Responses compliance checks and `openspec validate --all --strict`. Record results and verify that disabling the policy leaves existing sessions readable without migration. See [the local 17-case suite, negative control and three-host rollback](../../../docs/records/responses-local-acceptance-2026-12-27.md#integrated-follow-up).
