# Component update — 2026-12-31

## CPA v8.1.43

Merged upstream `c4aacbfdb7c41613685b4f5be3c5f8c1686c6708` into the [spool repair](cpa-spool-2026-12-31.md). Main advanced to `8ff92f7e2a748925a039adbfe1adc5f57a3a7fcc`. Run 52984970310 verified the source and built `ghcr.io/xz-dev/cli-proxy-api@sha256:5f5b4aab7fc107b1b061dffa3facc1320cd601b409c5b1bf3c7546d9e8866d68`. Run 52986132351 passed isolated dual-plugin checks. No capacity increase or performance qualification.

UTC: online backup at 15:02:00 passed two integrity checks and seven artifact checksum checks. The controller was interrupted after copying; it reopened and verified the same backup before deployment. Guarded apply 15:13:48–15:20:02 changed only the CPA image. CPA started at 15:19:22. Interruption duration was not measured. Initial local version comparison included a trailing newline from `git rev-parse`; independent live readback and the corrected comparison both confirmed the exact revision. The healthy replacement had zero restarts. Both plugins loaded and registered once. The 929 native model IDs, database file identity, namespace and 49 other containers matched. Re-preview showed no drift or held lock. Isolated compatibility rollback preview to `7d3987f1…` passed; repeat before use, do not restore stale quota data.

## Sub2API v0.2.34 preparation

Candidate `822793f81` passed targeted checks but failed two mixed 403 cases in the handler suite. It was not deployed. The pre-migration custom PostgreSQL dump passed checksum and inventory checks; the migration ledger contained 307 records and neither 254 nor 255. No restore or migration ran on that candidate. The first candidate push auto-followed eight annotated upstream tags; the new refs were removed atomically with expected-object leases. Subsequent pushes explicitly disable tag following.

## Sub2API v0.2.34 rollout

The follow-up `2f67e4cf` restored top-level provider account-state precedence on mixed 403s. Deployed `82e0684630067eee08aa4afe392373de57743762` includes that correction and per-occurrence encoding for eligible escaped media. Run 53001619207 passed 21 targeted tests, including four account paths, moderation and identity; the regular test and security jobs also passed. The regular workflow failed lint and cancelled shell. Test-only `9c235940` removed the new unchecked test write; the seven baseline lint findings remained. No runtime change or additional rollout for this test-only commit.

Guarded image-only apply ran 16:58:34–17:06:00 UTC, digest `sha256:1caa73214db24b8952b3325539779f58eb717448d5bb0dfe0933062e60396362`. PostgreSQL dump permissions, table inventory and checksum passed. The ledger advanced 307 → 309; migrations 254 and 255 were present, with the 8K check constraint and alert silences table. Do not undo schema changes or restore the old dump during an image rollback. Running revision, health, 49 peers, no drift and isolated rollback preview to `8285a690…` passed.

## CPA media follow-up

Run 53001683697 exposed an unrecorded byte-buffer write and a test race: the simulated upstream disconnect could precede completion of the prior write. The corrected test waits for delivery before requiring close 1009. Run 53005394576 passed and 53006814865 verified both plugins on `ddea26dfc6b6956d1eb7e8bdac410d615e23f197`. The updated media paths passed all 19 corpus cases offline in both forks. CPA additionally passed raw/HTML and session checks. This does not qualify every arbitrary URL or increase limits.

After the Sub2API change, a new 17:10:29 UTC online backup passed both integrity checks. Apply 17:18:42–17:23:32 UTC changed only CPA to `sha256:85f585a0e81e7af46c2d6861817356fde880ed75fa12eab9450894b64a966709`. The 929 native model IDs, database identity and 49 peers matched. Both plugins registered once. Both backend deploy previews showed no drift. CPA rollback preview to `5f5b4aab…` passed.

## Provider sidecar and final readback

The amd64 manifest for zcode-proxy 4.9.4 is `sha256:7b0c16c639892d862acb09bbb071ee28f3c8d7b268f5663494f9b8ce180c2677`. The image reports `f1f62db9`, the successful release workflow source and immediate parent of the version-bump tag. Following a registry EOF, preloading the exact digest and repeating the guarded preview succeeded. A private state archive was extracted, compared and checksummed before activation. Apply 17:37:19–17:39:15 UTC changed only the sidecar. The namespace owner and 49 peers were preserved. Zero drift and rollback preview to 4.9.3 passed. Do not overwrite newer login state with the archive.

All 50 containers ran; 14 reported healthy and 36 had no Docker health check. The three changed services reported the expected revisions and zero restarts. Exact interruption durations were not measured. No live rollback or paid inference ran. Grouped state changed at each deployment: earlier rollback previews are historical, not reusable approvals. The final shared network namespace inode matched the tunnel owner. Disposable renderer copies were removed after verification. For recovery, preview the sidecar first, then CPA and Sub2API in reverse order. Recreated peers can invalidate older identity checks even after an image reversal; stop on any mismatch and reconcile under a reviewed recovery plan. Tailscale v1.106.7 had no corresponding Docker manifest at check time; v1.106.6 was retained.
