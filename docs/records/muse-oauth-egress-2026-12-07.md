# CPA Muse (Meta) OAuth device-code egress — 2026-12-07

Operator-approved additive egress change so CPA can complete the Meta Muse OAuth
device-code login. Source of truth for endpoints: CLIProxyAPI `internal/auth/meta/meta.go`.

## Change

Two exact `bump` rules added to the `cpa` service in the private egress
`policy.json` (operator-owned OAuth destinations; nothing tracked changed):

| Domain | Methods | Anchored path |
|---|---|---|
| `auth.meta.com` | `POST` | `^/oidc/device/(authorization\|token)/($\|[?])` |
| `api.meta.ai` | `POST` | `^/muse-code/key($\|[?])` |

The mint endpoint is part of the login itself: without it the credential degrades
to the short-lived DCA token. Inference (`api.meta.ai/v1/...`) is deliberately NOT
opened; it is a separate follow-up once the exact paths are confirmed.

## Timing and interruption

UTC ~05:2x, 2026-12-07 (clock-inexact, order of minutes). `deploy-config.yml -e
component=egress-proxy` restarted only `egress-proxy`; observed interruption was
the few-second Squid restart, no client impact reported (low-traffic window).

## Checks

- Preview `--check --diff`: drift gate passed (remote tree matched deployed
  manifest), squid `-k parse` validation passed, effective delta was exactly the
  two rules.
- Bounded realistic probes from the CPA network namespace through
  `cpa-egress-relay:3128` after activation:
  - `POST https://auth.meta.com/oidc/device/authorization/` with the real Muse
    client ID → HTTP 200 with a live `device_code`/`user_code` (pending code left
    to expire unused, 600 s TTL).
  - `POST https://api.meta.ai/muse-code/key` with a bogus token → HTTP 401
    `Invalid access token` from Meta (not a Squid block), proving path admission.
- `egress-proxy` container `Up (healthy)` after restart.

## Cleanup / rollback

Throwaway `curlimages/curl` probe image removed from the host. No container,
Compose, or CPA configuration changed. Rollback: remove the two rules and re-run
the same deploy-config playbook.
