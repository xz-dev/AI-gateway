# Manual retry branch guard — local reproduction, 2026-12-26

**Scope:** Pi fork `a499f530ec`, the revision used for the isolated CLI check. No live session, transcript, screenshot or private configuration was read. This identifies the rejection path, not what changed in the reported session.

`AgentSession.retry()` snapshots the session, leaf, generation and entry count before starting (`packages/coding-agent/src/core/agent-session.ts:3214–3220`). The first retry assistant runs `commitContinuation` at `:2069`. `SessionManager._stateAppendedSince` checks new local entries before publication (`packages/coding-agent/src/core/session-manager.ts:1891–1917`). `Session branch changed before retry continuation could be committed` means either a new entry was not an allowed custom-state/usage child of the expected chain, or the selected leaf no longer ended that chain. Changing away and back can instead produce the distinct `Session changed` generation error.

In an in-memory fixture, take the snapshot after a user entry and a custom-state child. Perform one operation, then attempt to commit an assistant on a sibling from the user entry. Every rejection left the pre-commit leaf unchanged.

| Intervening operation | Result |
| --- | --- |
| None, or `appendCustomEntry` on the expected leaf | Accepted |
| `appendCustomMessageEntry` even with display disabled | Exact branch error |
| `appendLabelChange` or `appendSessionInfo` | Exact branch error |
| `appendThinkingLevelChange` or `appendModelChange` | Exact branch error |
| `branch` to the user entry | Exact branch error |

The distinction between custom **state** and custom **message** matters. The error does not prove a human switched branches, a WebSocket dropped, or the gateway retried. Do not remove the guard: the same boundary prevents committing an assistant or executing tools on the wrong branch.

Verification: in the isolated revision's `packages/coding-agent`, with a clean HOME and `PI_OFFLINE=1`, run `vitest run --no-cache test/suite/manual-retry.test.ts`. 29/29 passed, including a move onto pre-existing state, a branch round trip and a failed publication preventing tool execution. The separate development tree lacked `@earendil-works/pi-schema`; it was not used as a substitute for the installed revision.

To distinguish a specific recurrence, collect only the build, manual versus automatic retry, entry **types** added while waiting, and whether the active leaf changed. Do not copy messages, session IDs, request bodies, tools or credentials. No Pi change, restart or release was made.
