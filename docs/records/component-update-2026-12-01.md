# Production component rollout — 2026-12-01 UTC

Two image-only changes, one container at a time, through the guarded component
playbook. The operator asked for a direct rollout and accepted the interruption,
so the low-traffic connection sampling was skipped; every apply still used a
fresh `--check --diff` plan and its own approval digest. Client interruption
duration was not measured.

| Component | Previous → live | Apply accepted (UTC) | Acceptance |
| --- | --- | --- | --- |
| CLIProxyAPI | 8.1.8 capacity/SSE fork (`88eb8c49ee77…`) → 8.1.10 (`10b815164a84…`) | 09:25:06 | Source `ebab0c92ecda`. Container healthy; both installed plugins registered in production (`codex-auto-reset` 0.3.0, `cpa-quota-estimator` 0.23.0). |
| Sub2API | v0.2.25-based fork (`f72ac8544f0b…`, revision `6ffd757b3b`) → v0.2.26 (`2e65506ba753…`) | 09:28:49 | Revision `e500f09132fc`. Container healthy. |

Final readback: 48 containers running, zero restarts on the new containers,
writer lock released after each apply. Authorized `/v1/models` returned 200 with
502 models and a short `gpt-6.2-astra` Responses stream ended at
`response.completed` with nonempty output after both applies. No rollback was
needed. Old images and the guarded snapshots were retained.

## Candidate validation

- CPA: focused Go packages (bodyspool, config, util, api, sdk handlers,
  cliproxy auth/session/usage, runtime executor, pluginhost) passed
  `go test -count=1`. The exact published image loaded and unloaded both
  installed plugin binaries offline with the network disabled.
  [CPA publish run](https://github.com/xz-dev/CLIProxyAPI/actions/runs/46606264457).
  Registry digest verified independently of the CI log.
- Sub2API: `go test -count=1` passed for `internal/service` and
  `internal/handler`, including the CI filter set (Responses, Codex, capacity,
  passthrough, decode sites). [Image publish run](https://github.com/xz-dev/sub2api/actions/runs/46610332885)
  succeeded; digest verified from the registry. The lint-clean follow-up
  (`15b294cca2`) only removes unused test helpers and changes no deployed bytes.

## Merge notes

- CPA v8.1.10: two conflicts, both unions. `prepareRequestAfterAuth` keeps the
  downstream body-spool gate and adds the upstream antigravity credential
  ownership check and home copilot caller scope. The home execution path keeps
  the body-spool error short circuit and takes the upstream
  `SkipQuotaObservation` result field.
- Sub2API v0.2.26: five conflicts. The moderation queue takes upstream's lazy
  on-demand allocation, which supersedes the downstream pointer-queue fix
  (stricter: no reservation until the first enqueue). The compaction rewrite
  takes upstream's version so duplicate JSON keys keep last-value semantics.
  The compact SSE failure event keeps the downstream structured error object
  and adds the upstream requested-model field. The page-context normalizer
  keeps the downstream charge-first signature and adds the upstream
  `terminal_info` source.

## Upstream pull requests

Rebased onto current upstream main and force-pushed the same day:

- Wei-Shaw/sub2api #8302: clean rebase, mergeable.
- Wei-Shaw/sub2api #7217: conflicts resolved by keeping the newer upstream
  in-flight balance reservation and routing its session inputs through the
  PR's resolver. Builds; mergeable.
- Wei-Shaw/sub2api #8191: the runtime rule chain takes upstream's (which now
  preserves structured error fields itself); the PR's client-path preservation
  and tests remain. The call site accepts the extra return value upstream
  added. Builds and the passthrough tests pass; mergeable, CI unstable.
