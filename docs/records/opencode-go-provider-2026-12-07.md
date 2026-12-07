# OpenCode Go provider — 2026-12-07 UTC

The existing `opencode` provider (an `api-keys` Codex entry, prefix `opencode`)
pointed at the Zen channel `https://opencode.ai/inference/openai/v1` and was
disabled by `excluded-models: ["*"]`. The subscription is OpenCode Go, whose
catalog publishes Responses models at
`https://opencode.ai/inference/go/openai/v1`, and Go rejects requests that lack
a stable `x-opencode-session` header (400 `MissingSessionID`), which is also
what keeps a conversation pinned to one backend for prompt caching.

## Change

- `base-url` → `https://opencode.ai/inference/go/openai/v1`.
- `headers: {X-Opencode-Session: "$X-Opencode-Session"}`: CPA 8.1.10 expands a
  `$HEADER` value from the inbound request header of that name, so the
  client's session id passes through unchanged. Requests without the header
  omit it upstream.
- `websockets: false`: the Go channel has no websocket endpoint.
- Removed the entry's `excluded-models: ["*"]`. The existing model list was
  kept; CPA exposes only the names that resolve against the live catalog.
- Egress: two CPA rules for `opencode.ai`, `tls: bump` —
  `GET ^/inference/go/openai/v1/models($|[?])` and
  `POST ^/inference/go/openai/v1/responses($|[?])`.

## Window

Private backups in `/root/AI-gateway/.ai-ops-state/opencode-go-20261207T102441Z/`
(0700, files 0600): config, policy, generated squid.conf, manifest, container
identity list, and an online SQLite backup of
`data/cpa/runtime/cpa-quota-estimator.sqlite` (`integrity_check=ok`, 214 s).
Established connections on `:8317`, sampled three times ten seconds apart:
0, 2, 2.

| UTC | Event |
|---|---|
| 10:24:41 | Online backup started; integrity verified before any change |
| 10:30:30 | Adopted the stale egress manifest (see deviation) |
| 10:31 | Egress policy applied; `egress-proxy` recreated, healthy at 12:15:31 container time |
| 12:17:51 | Stopped recovery loop, paused cpa-model-sync, stopped only `cli-proxy-api` |
| 12:17:53 | Config rewritten in place; CPA started |
| 12:18:07 | CPA healthy, restarts=0; model-sync unpaused |
| 12:19:33 | Second stop for the missed `excluded-models` removal (see deviation) |
| 12:19:50 | CPA healthy again, restarts=0; recovery loop confirmed started |

Stop-to-healthy was 14 s the first time and 14 s the second. The container-id
set hash of all other containers was unchanged before and after
(`23bde982…c71fab`). Final config SHA-256
`e2d34bc6480c19afe21a050f8cec7d20992495ddece180ec479a64f65b2750d7`.

## Verification

- CPA `GET /v1/models` (local, authenticated): HTTP 200, the `opencode/` prefix
  now lists the live Go catalog (Responses, chat and messages families),
  including `grok-4.7`, `gpt-5.6-luna`, `gpt-6-luna`,
  `muse-spark-1.2-contributor`, `muse-spark-1.3-contributor`,
  `subq-savant-1.4-free`.
- No error, fatal or panic lines in the new container logs.
- `egress-proxy` healthy; a pre-existing client kept reaching the old Zen path
  `GET /inference/openai/v1/models` with HTTP 200 through the unchanged rule.
- Recovery loop `started`; cpa-model-sync running and unpaused.

## Deviations

- **Stale egress manifest.** `data/egress-proxy/generated/` had been regenerated
  manually at 15:49 local while `.manifest.txt` stayed at 13:40, so the drift
  gate failed. The three mismatched files (`policy-0-bump-domains`,
  `policy-0-connect-domains`, `squid.conf`) were proven byte-identical to a
  fresh local render of the same policy except for the `policy-sha256` comment.
  The manifest was regenerated in place from the live tree (old copy kept in
  the backup) and the deploy then showed exactly the two new rules.
- **First config edit missed `excluded-models`.** The removal pattern assumed
  the wrong indentation, so the entry stayed excluded and `/v1/models` showed
  no `opencode/` models. The second stopped window removed the two lines with
  an exact match. No other value changed.

## Rollback

Restore `config-window-before.yaml` over `data/cpa/conf/config.yaml` in place,
stop and start only `cli-proxy-api` with
`docker compose -p ai-gateway up -d --no-deps --no-build --pull never cli-proxy-api`,
and redeploy the egress policy from `policy-before.json`. Do not restore the
SQLite backup over the live database.

## Cache affinity (checked later the same day)

Two same-session Responses calls (33106-token shared prefix, stable
`X-Opencode-Session`, `prompt_cache_key`) against `opencode/subq-savant-1.4-free`
returned `input_tokens` 33106 both times, with
`input_tokens_details.cached_tokens` 0 then 33024 (99.8%) and the matching
`opencode.tokens.cache_read` 0 then 33024. The header passthrough is what makes
this work: with `X-Opencode-Session` the upstream answers 200, while the same
request carrying only `X-Session-ID` is rejected with 400
`Request is missing x-opencode-session`. CPA forwards the client header and does
not synthesize one, so a client that sends no stable session id per
conversation gets no cache affinity from this provider.

Not verified: a paid model (the Go 5-hour limit was exhausted during the
check), and websocket transport (disabled for this entry).
