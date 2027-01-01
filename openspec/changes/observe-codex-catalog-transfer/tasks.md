## Evidence review — 2026-12-25

The [preflight](../../../docs/records/codex-catalog-transfer-2026-11-20.md) and [runbook](../../../docs/records/codex-catalog-observation-runbook.md) establish preparation only. No activation receipt, observation coverage or closeout was verified for 2.1–3.2. The [catalog gzip rollout](../../../docs/records/front-catalog-gzip-2026-12-21.md) is a separate mitigation. Decide whether the observation is still needed before requesting a window; do not start logging for this review.

## 1. Build the bounded observer

- [x] 1.1 Implement the temporary local receiver with private permissions, a strict event schema, bounded storage and explicit coverage/fault reporting. Do not persist datagrams or forward them to the host journal.
- [x] 1.2 Rehearse against the pinned front image: intact and truncated identity/gzip responses; matching access IDs; unrelated, malformed and sensitive inputs dropped; ordinary log stays at `warn`.
- [x] 1.3 Rehearse early rollback, expiry, receiver failure, controller loss, interrupted receiver startup, an enduring old worker, and intervening configuration drift. Verify discard-only drain, restoration, and complete process and endpoint removal without overwriting unrelated work.

## 2. Open the window

- [ ] 2.1 Obtain green CI and independent review. Verify one writer, protected backups, a fresh preview, rotation/headroom, receiver readiness and the armed host-side rollback before activation.
- [ ] 2.2 Apply only the reviewed logging delta. Read back the two destinations, `10s` timeout, baseline health and unrelated container identities. Record verified UTC start and hard stop. Generate no production requests.

## 3. Close and report

- [ ] 3.1 Observe independent natural catalog failure signals and native events. Classify with front access ID, sent bytes and timing; record coverage gaps. No timeout change or automatic mitigation.
- [ ] 3.2 At the first confirmed transfer failure, deadline or fault, stop persistence and restore normal logging. Keep only a discard-only socket until old workers exit naturally and report incomplete teardown after 15 minutes. Remove temporary resources, verify readback and record the result (including inconclusive results). Validate, review the receipt and archive only after verified closure.
