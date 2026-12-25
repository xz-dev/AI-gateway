## Why

A single stalled request can suppress a pooled target even when other credentials still work. CPA knows the credential that failed; AISIX and Sub2API do not.

## What Changes

- **BREAKING** Require explicit `cooldown.enabled: false` on every AISIX direct model, including `*`. Keep bounded fallback within a request and do not change affinity or retry budgets.
- Retire the two unavailable GPT alternatives in the private candidate. Keep the logical names and their Codex targets.
- Set Sub2API's native first-output guard for streaming OpenAI Responses to 300 seconds, or 360 for high, xhigh and max. Set the separate AISIX stream timeout to 360 seconds. Do not change account cooldown, retry settings, auth or quota checks as part of this timeout adjustment.

## Capabilities

### Modified Capabilities
- `aisix-model-routing`: make failure handling request-local and delegate credential cooldown to CPA.
- `cpa-first-catalog-routing`: enforce the same disabled policy on the wildcard.

## Impact

Changes the policy gate, examples, tests, documentation and private configuration. The two services require separate deployment previews. No CPA or Sub2API image change, provider source patch or access override is included.
