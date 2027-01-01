# Foreground recovery: host retry identity gate

**Decision: permit further plugin-only validation, not live claims.** This is a prerequisite result, not evidence of gateway replay. A candidate must match the complete input within an unsettled operation, not just a history prefix.

## Offline reproduction

Use stock Pi 1.10.0 and the built fork at `a499f530ec`, each with its own dependency tree. Set `PEERS` to the absolute `node_modules/@earendil-works` directory and `RETRY` to the absolute `pi-retry/index.ts` at `3e50473`. Run for each tree:

```sh
probe_home=$(mktemp -d /var/tmp/pi-identity-home.XXXXXXXX)
env -i PATH="$PATH" HOME="$probe_home" OPENAI_API_KEY=synthetic timeout 20 node "ci/foreground-retry-identity.mjs" "$PEERS" "$RETRY"
```

The fixture uses the actual AgentSession, extension loader, retry scheduler and request preparation. It substitutes the final provider with an in-memory stream. No real tools or provider requests run. The summary has its own test signal for labeling, not for production matching.

## Observations

Both runs passed. Each produced six provider calls: initial partial-text failure, branch summary during backoff, automatic retry, identical manual prompt, failure followed by cancellation of the wait, and a prompt on a branched session. Both failures got the extension marker and `auto_retry_start`. Only the first led to a retry. The failed turns had identical `turn_end` outcomes (`error`, `continue=false`).

- The SDK session subscriber observes scheduling. Scheduling is not proof that the next call consumes that retry. The public extension's `agent_end` event contained only type and messages. `agent_settled` separated the successful retry from the next manual prompt in this trace, but did not identify the owner of the provider call.
- The summary and branched session used different routing IDs from the main request. The retry and repeated prompt both retained the original session ID and used new abort signals. Neither received an explicit retry relation or stable operation identifier in the provider options. `identity` described client attribution. `turn_end.messageEntryId` was not supplied as a retry reference to the provider.
- In the stock `AgentSession._installAgentRequestProjection` path, the previous failure is available to virtual routing, not passed as a retry reference for an ordinary physical model. Changing model routing is outside this change.

The public `context` hook and the ordinary provider shared the current attempt's abort signal on both hosts. The concurrent summary did not share it. The next retry's signal differed from the failed attempt's. The hook could see a `context_edit` omitting the exact failed `turn_end.messageEntryId`. However, the cancelled wait left that same omission visible at settlement. Stock `_prepareRetry` writes the edit **before** its abortable wait. The edit identifies a past omission, not a grant to a particular future invocation. A one-use mapping from signal to context can isolate a current attempt, but linking it to a previous attempt would additionally depend on lifecycle ordering and the absence of intervening work. This trace does not establish that contract.

## Actual outer calls after a WS interruption — 2026-12-26

`ci/foreground-outer-retry.mjs` (`a65d369`) keeps the real AgentSession scheduler, extension loader and `pi-retry` `3e50473`. It dispatches the prepared turn through the actual companion `7014e65` `streamSimple` in strict WS mode. The synthetic loopback origin accepts each create and assigns a new generation. Retention is off. A fresh temporary home uses one configured host retry and a single counter tool. No hosted model, persistent user data or live credentials participate.

Run on each of the two Pi dependency trees above. Prepare the companion from `git archive 7014e65` using its locked dependencies, and point its `node_modules/@earendil-works` at the selected host peers in that isolated copy only. Use a host with the matching `typebox` package. `PEER` is the prepared companion directory; `RETRY` is the extension entry file.

```sh
probe_home=$(mktemp -d /var/tmp/pi-outer.XXXXXXXX)
env -i PATH=/usr/bin:/bin HOME="$probe_home" TMPDIR="$probe_home" OPENAI_API_KEY=synthetic PI_SKIP_VERSION_CHECK=1 timeout 35 /usr/bin/node ci/foreground-outer-retry.mjs "$PEER" "$RETRY"
```

Stock 1.10.0 and the `a499f530ec` build returned the same counts, five cases per host. All HTTP POST and GET counts were zero. Each WS create in this test used a new upgrade. A create is an accepted synthetic request, not evidence of real provider execution or a charge.

| Fault/control | Scheduled retries | Provider calls | WS creates | Tool executions | Upstream completions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Partial tool arguments, no pi-retry | 0 | 1 | 1 | 0 | 0 |
| Partial tool arguments, pi-retry | 1 | 2 | 2 | 0 | 1 |
| Same failure, cancel the outer wait | 1 | 1 | 1 | 0 | 0 |
| Complete tool, ordinary result turn | 0 | 2 | 2 | 1 | 2 |
| Disconnect before ID on every first-call attempt | 1 | 2 | 5 | 0 | 1 |

A first positive-control run accidentally disabled its own counter through `tools: []`. The final fixture admits only `probe`, asserts it is active and verifies one execution. The partial cases verify the parser actually emitted a tool block. The marker appears in both the retry and cancellation cases, not in the pre-ID case. It is neither evidence of a resumed response nor necessary for Pi to recognize a network failure. Before ID, the first invocation used its original plus three additional attempts, then Pi invoked the provider again. If the origin had already started work, that pattern could duplicate cost. No production policy changed. Other hosts, retained cross-invocation ownership, previously committed tool effects and usage reconciliation remain unverified.

## Plugin-only follow-up

Repeat with `PROBE_QUEUE=1` inside `env -i` to enqueue an identical follow-up during the retry wait. Both hosts passed both modes. With no queue, only the actual retry matched the complete synthetic request and the public context binding for the omitted failure. The summary, manual repeat and fork did not claim it. Cancellation cleared pending state at settlement before new input. With a queued follow-up, the original retry still reached the provider with `hasPendingMessages()` true, followed by a separate call for the queued input. Neither claimed the pending response. This check simulates eligibility only: rejection does not authorize a replacement create.

The accepted convention treats an otherwise indistinguishable repeat inside the same unsettled task as a retry. An observable new input, cancellation, compaction, ambiguous tool ownership or a competing claim must block reuse. The synthetic fixture compares provider context rather than final wire bytes. It does not prove automatic compaction behavior, tool reconciliation, 300-second retention or compatibility with other host versions.

## Opt-in terminal-loss controls — 2026-12-27

Use the outer probe command above with `PROBE_OWNERSHIP=1` **inside** `env -i` for eight cases instead of the default five. For this comparison use companion `126f9a1128f8132231d04c9114b1dc485077b156` and `pi-retry` `bf675e1a1c9eb9ec2e2ed2174e21ee5f188c5e81` (not the unavailable historical `3e50473`). Both modes passed on each isolated tree. Both report Pi 1.10.0, but `pi-coding-agent/dist/core/agent-session.js` SHA-256 differs: stock `a0468f1cd0ac56c235df4b88d57771c24b44f0088aca2b4c5c1ba7ec1a30496f`, rebuilt `4d8b72e44a25243ee1cfbc9d110899510f4a8fd9aa00a7bdf27c4afe563137f8`. These identify files, not verified host revisions.

Each opt-in run saw 22 calls, 22 WS creates, zero HTTP requests and eight counter executions. Cutting after text and a complete tool item but before the terminal left one counted tool call, zero executions and zero tokens for the failure. Automatic retry, cancellation followed by `agent.continue()` and cancellation followed by tree navigation and a new identical prompt all reproduced the failed create byte for byte. A plain manual repeat did not. Before dispatch, the public context still showed the same omission on continuation as on retry, but only continuation had already settled (`aborted=false`). Tree navigation also exposed a new input and `session_tree`. The SDK subscriber saw retry failure before redispatch on cancellation and success only after retry dispatch.

In the post-commit control the public hook already saw one tool result. Repeating the same tool ID and arguments across distinct synthetic generations executed the counter on calls 1 and 3 (six tokens total). This is not a billing or same-generation replay result. Lifecycle observations can veto reuse; they do not grant ownership of displayed text, effects or usage. No retention, expiry or cross-call claim was tested.

## Opt-in SSE terminal loss

Run the same pinned ownership comparison with `PROBE_OWNERSHIP=1 PROBE_SSE=1 PI_OFFLINE=1` inside `env -i`. The loopback origin ends a successful HTTP stream after the text and complete tool item, before `response.completed`. This is clean EOF, not a TCP reset. The probe compares raw POST payload bytes (possibly compressed), not headers. `creates` counts WS creates only.

Both dependency trees passed the eight cases: 22 POSTs, no GETs or WS upgrades, 16 `shown` deltas, eight executions and 28 reported tokens per tree. Retry, continuation and branch repeated the failed payload; manual repeat did not. Cancellation alone stopped at one POST with no execution or usage. Post-commit produced four POSTs, effects on calls 1 and 3, and six tokens. As with WS, identical payloads do not establish ownership or billing.
