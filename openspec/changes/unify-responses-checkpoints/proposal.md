## Why

A missing response ID on the latest assistant turn can force a long Pi session to upload its entire history, even when Keeper still holds a compatible ancestor. The current client also excludes explicit SSE and can reject a matching history solely because the new turn uses different generation settings.

## What Changes

- Record the response ID and verification metadata on each eligible completed assistant turn, including tool-use turns. A turn without a usable checkpoint must not erase its ancestors.
- For a **new** Responses generation, find the longest verified history prefix on the active branch. Send its `previous_response_id` and the exact remaining input, including any complete intervening turns.
- Share selection across SSE and WS. Allow a stored parent to cross connections or transports only where the endpoint supports it. Preserve caller-owned references, storage choices, credential isolation and explicit transport selection.
- On compatible endpoints, accept changes to the model, reasoning effort, tool definitions and top-level instructions when the target model's encoded history still matches. Do not treat tool calls, results or historical system messages as settings.
- Show the actual transport, ancestor selection, rollback distance, input sizes and fallback reasons in `/provider-info` without exposing private data.

## Capabilities

### New Capabilities

- `responses-history-checkpoints`: Reuse verified, completed Responses history across eligible Pi turns and transports, with safe fallback and observable selection.

### Modified Capabilities

None. The existing gateway routing, history expansion and affinity contracts remain in force.

## Impact

The companion OpenAI API extension owns selection and diagnostics. This repository defines the integration contract and verifies it against Keeper. Changes to the independently maintained extension require its own scoped work. Reuse Pi, the existing OpenAI SDK and Keeper. No new production dependency, protocol extension, Pi fork release or gateway deployment is required by this plan.

This change reduces client upload volume, not necessarily upstream token use or billing. It does not resume an interrupted generation, change retry budgets or alter the 300-second retention policy in `retain-foreground-responses`.
