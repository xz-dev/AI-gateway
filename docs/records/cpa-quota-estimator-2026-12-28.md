# CPA quota estimator 0.24.1 → 0.25.1 — 2026-12-28 UTC

The operator approved a CPA-only stopped window and an exception for this plugin's `store.version` and `store.release-tag` only. The [official v0.25.1](https://github.com/Autsunset/cpa-quota-estimator/releases/tag/v0.25.1) Linux amd64 shared object matched SHA-256 `e8b0b53a64c9f472ce304ba9aa1a8211f770bf7fd7b89087764aef22d95098d4`. Its GLIBC 2.34 requirement is met by the running image's 2.36.

## Diagnosis before the window

Bounded CPA file logs showed three management `/summary` 500s (4.405, 3.617 and 1.336 seconds). The separate 404s were `/pricing-settings/task` (1, 0 and 0 ms), **not** `/pricing-settings`. Version 0.24.1 returns 404 when no matching pricing task exists. Dashboard HTML 200 did not prove summary readiness.

Read-only snapshot checks found no malformed segment features/flags, invalid saved coverage mode, or non-nullable scan anomaly in the checked summary queries. The weekly secondary percentage can be NULL by design. Cycle totals and segment costs used indexes with temporary sorting. These checks do not identify the HTTP 500's cause.

## Window and verification

- A fresh online SQLite `Connection.backup` using a consistent read transaction passed `integrity_check` on host and controller. Protected copies of the live config, selected old binary and snapshot matched by SHA-256. Ansible check mode previewed the staged candidate. The preflight found 34,174 MiB disk and 2,863 MiB host memory available.
- With the writer lock held, three inbound samples ten seconds apart were 9/8/8. At 06:37:07 OpenRC recovery was stopped, model-sync paused and only CPA asked to stop. At 06:37:11 CPA was stopped, its config matched the backup, and the old binary was retained outside the loader directory. The new versioned binary was installed and the two selectors rewritten in place. The pre/post configs differed by exactly the two expected bytes. No hot reload or manual database repair was used.
- The same CPA container restarted at 06:37:11. By 06:37:33 it was healthy, the mapped quota hash matched the release, the auto-reset hash was unchanged, and both `missed_advanced_early_resets_v3` and `quota_segments_v4` were complete. The native inventory matched all 926 prior model IDs at 06:37:35. All 49 neighbors retained their identities, image IDs, start times and restart counts. Model-sync and recovery were running and the lock was released at 06:37:36. Stop request to verified health was about 26 seconds; user-visible interruption was not measured.
- The 06:38:23 online snapshot (1,198,899,200 bytes) passed host and controller integrity checks and hash verification, as did the post-window config and library hashes. The original 1,983,330-event cohort retained its count, token-category sums, rounded cost and failure count. The snapshot contained 120 additional events, seven observed after health. Both markers remained complete. The number of cycles and early resets was unchanged; completion does not imply a historical split.
- Follow-up showed zero CPA restarts or OOM and increasing post-health event counts. At approximately 06:47 the newest observation in the last 500 rows was about six minutes old; sustained ingestion freshness remains unverified. No authenticated dashboard client was available for direct readback and no new summary request appeared in the bounded post-start log sample. **Deployment verified; resolution of the original HTTP 500 remains unconfirmed.** No paid probe, credential creation or reset occurred.

## Passive dashboard check — 2026-12-29 UTC

From 03:17:29 inclusive to 06:44:06 exclusive, one CPA log contained 17,448 access records.
None matched `GET /v0/management/cpa-quota-estimator/summary` in v0.25.1.
No matching lines went unclassified. The file spanned
the start boundary through 06:44:05, with no time exclusions or collection limit reached. CPA identity
matched before and after the read. These are zero requests, not zero errors on a tested endpoint.
There is no status or latency sample. Confirm the summary with the original signed-in dashboard.

## Rollback

In a separate reviewed stopped-writer window, recheck config drift and restore only the previous binary and quota selectors, then reverify mappings, health, inventory, sync and recovery. Do not overwrite newer usage with an old database; database recovery would require a separate decision and loss accounting.
