# Luna fallback for memory — 2026-12-30 UTC

13:03: deployed the private AISIX resources with `deploy-config.yml` after a scoped preview. The bare Luna route now tries `openai-api/gpt-6-luna`, then `codex/gpt-6-luna` once on retryable failures including 429. This changes bare-name traffic globally. Only AISIX was recreated; interruption duration was not measured. The optional admin probe returned 127. Controller and deployed checksums matched, other container identities were unchanged, and the final preview reported no changes or orphans.

By 13:06:40 the Sub2API account update was complete. `GET /api/v1/admin/accounts/:id` returns a `data` object with redacted credentials. `POST /api/v1/admin/accounts/bulk-update` scoped to one account with only `credentials.model_mapping` returned one success and no failures. Read-back preserved other visible credential fields, bridge settings, groups, priority, status and concurrency. No temporary keys were created.

13:06:40–13:07:46: 17 bare Luna access records reported HTTP 200 with one fallback to Codex. Hindsight completed a background retain batch. This does not establish backlog recovery or primary availability.

Rollback: restore the three memory aliases to `openai-api/gpt-6-luna` through the same scoped admin operation after fresh read-back. Restore the pre-deploy managed AISIX resource and reconcile the controller copy. The previous route used Codex only. Reverting the aliases while the primary is limited will reintroduce failures.
