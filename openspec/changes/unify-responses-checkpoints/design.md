## Context

See [proposal.md](proposal.md). In the companion extension at `004e107`, `src/checkpoint-adapter.ts` stops at the newest assistant message. `src/response-checkpoints.ts` compares a whole request envelope and rejects assistant or opaque output anywhere in the suffix. `src/responses-websocket-fetch.ts` also compares the warm socket's request separately and bypasses automatic checkpoint selection on SSE. Changing only the search loop would still reject most older candidates.

Keeper can expand a known parent and remove its reference before forwarding. An unknown parent can instead pass through to a native upstream. A response ID therefore proves neither persistence nor portability. Pi can also change or remove reasoning blocks, signatures and tool IDs when it encodes history for another model.

## Goals / Non-Goals

**Goals:** Give `stream` and `streamSimple` one selection rule for both transports. Require the upstream input obtained by expanding the delta to equal the full input Pi would send for this turn. Preserve all current generation parameters.

**Non-Goals:** No new SDK, model compatibility database, session store, provider-side prompt cache, transport upgrade policy or changes to Keeper's retention defaults. No resumption of incomplete output or new right to repeat a request. [Foreground recovery](../retain-foreground-responses/design.md) remains a separate decision before new-generation planning.

## Decisions

### 1. Use per-turn evidence, not a session-wide last ID

Reuse `AssistantMessage.responseId` and `responseCheckpoint` on the active Pi branch. A completed tool-use response is a completed model turn even when the agent loop continues. Keep its ID distinct from message IDs, call IDs, stream IDs and recovery credentials. Record a reusable checkpoint only after a successful terminal with a valid ID, an exact output boundary, known full ancestry and evidence that the endpoint retained the represented history. A missing ID does not invalidate a complete local message as part of a later suffix.

Bind the checkpoint to the **logical full input plus encoded output**, not just the delta sent on the wire. This keeps a checkpoint created from a continuation usable on later turns. Reuse the SDK encoder and current canonical prefix validation. Preserve order, IDs, opaque values and tool relationships. Never persist raw credentials, full duplicate transcripts or pending recovery state. Use a versioned format for changed compatibility semantics. Read old metadata under its original strict rules only. Skip old entries that lack sufficient evidence instead of rewriting saved sessions.

### 2. Separate access, current settings and history

Use existing endpoint policy and credential scope. A shared history domain requires the same authenticated provider, canonical destination, account, relevant headers and compatible adapter semantics. Map HTTP and WS to that domain only for a verified shared store. Do not remove transport from every scope hash. A socket-local reference remains tied to its live connection. A fork can inherit a compatible completed ancestor, never a sibling or a pending operation.

For verified Keeper history expansion, compare the following groups separately:

| Group | Decision |
| --- | --- |
| Model, reasoning effort, tool definitions and choice, parallel tool setting, top-level instructions, sampling, output limit and service tier | Send the current values. Differences alone do not invalidate a verified prefix. |
| Encoded `input`, including historical system/developer messages, reasoning, calls, results and opaque items | Compare against the target model's actual representation. A setting that changes encoding can still invalidate a prefix. |
| `store`, cache policy and endpoint capability | Gate reading an existing parent separately from capturing a new one. Never force persistence to get a hit. Respect disabled caching, model exclusions and explicit privacy choices. |
| Unknown fields or unverified providers | Retain conservative matching and existing supported paths. Do not assume shared storage or parameter independence. |

A caller-specified parent takes precedence. Do not strip it, replace it or synthesize history from a partial input. `store:false` does not erase a previously stored parent. A policy-permitted read of that parent does not make the new response portable. Keeper's own cache settings are not permission to override a caller's storage choice.

### 3. Select the longest verified prefix locally

1. After any pending recovery decision, prepare the current full request once with Pi's target-model encoding and payload hooks. Keep an unmodified baseline for comparison and permitted repair. Verify the selected scope again if a hook or transport change alters the final request.
2. Enumerate completed candidates on the active ancestry only. Exclude stale, malformed, foreign, ineligible or known-rejected references. Check candidates in descending represented input length, nearest ancestor first on ties. Stop at the first valid match. Never probe remote IDs with speculative creates.
3. Require a matching canonical prefix bound to the candidate ID, a complete turn boundary and a nonempty suffix. Reconcile the remaining items against the encoded local turns. Accept complete intervening assistant outputs and their tool results in order. A tool result immediately after the boundary can refer to a call in the parent. Reject unaccounted fragments, unresolved references, duplicate effects or opaque items whose exact round trip is unknown. Keep the existing full-history safety check.
4. Send the chosen parent and exact suffix using the requested transport. A warm WS anchor is a candidate, not a shortcut around these checks. Explicit SSE remains a streaming HTTP POST. Auto transport changes require only a new eligibility check, not a second independent history. Never promote connection-local state to a cross-connection reference.

Example: A and B have stored IDs, C completes without one, and D is the new turn. If B matches, send B's ID plus everything after B, including C. If a model change alters B's encoded reasoning but leaves A intact, send A's ID plus the target encoding of B, C and D's new input. Do not replay tools. If no prefix matches, use the valid full request.

### 4. Keep fallback bounded and visible

Differentiate a local miss from a server rejection. A local miss costs no network request. Only a definitive, pre-execution parent rejection can invalidate an automatically selected reference and enter the existing bounded repair path. Use the saved complete request if permitted. Never walk remote parents by retrying creates. Unknown delivery, partial output, cancellation, authorization failures and unrelated API errors are not parent misses. Do not reset retry budgets, bypass cooldown or convert a provider error into success.

Report `SSE/full`, `SSE/continuation`, `WS/full` or `WS/continuation` for the actual new create. Reserve `/recovery` for reads of the same generation. In `/provider-info`, show the selected ancestor by relative position, assistant turns skipped (zero for latest), candidates checked, matched and remaining item counts, full and transmitted input sizes in UTF-8 JSON bytes before compression, and a bounded reason for a miss or repair. Scope observations to the active session and endpoint. Display unknown measurements as unavailable, not zero. Do not issue a model request for diagnostics.

### 5. Reuse protocol and runtime components

- [Open Responses 2026-04-24](https://www.openresponses.org/specification/2026-04-24) defines the prior input plus output plus new input model and the distinction between stored and socket-local history. Use its [compliance tests](https://www.openresponses.org/compliance) for applicable wire behavior, not as proof of ancestor selection.
- [OpenAI Responses](https://developers.openai.com/api/reference/resources/responses/methods/create) documents top-level instructions and storage. The [Node SDK](https://github.com/openai/openai-node) supplies the existing HTTP/SSE and WS transports. The [Agents SDK tracker](https://github.com/openai/openai-agents-js/blob/main/packages/agents-core/src/runner/conversation.ts) illustrates retaining a previous usable ID and tracking unsent items. Do not import internal runner state or create a second agent loop.
- [Gemini Interactions](https://ai.google.dev/gemini-api/docs/interactions) separates history from per-turn settings. [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) illustrates backward prefix lookup. These are design references, not wire guarantees for Keeper. Do not copy Claude's block limit or equate upload reduction with a prompt cache hit.

## Risks / Trade-offs

- **Incorrect cross-model history** → compare expanded input with the full target-model baseline, including transformed reasoning and call IDs. Fail closed on missing ancestry.
- **Long sessions and repeated misses** → encode once, filter cheap incompatibilities first, avoid materializing every historical request, and measure worst-case search on a long synthetic branch.
- **Provider or host differences** → validate both plugin entry points, preserve conservative legacy behavior and report unsupported combinations. A successful catalog request is not evidence of history reuse.

## Migration Plan

1. Establish isolated full-input controls and four transport-pair fixtures first. Coordinate client work in the extension's own repository. Do not change existing production settings.
2. Verify compatibility with old sessions, disabled policy and plain third-party endpoints before enabling the shared policy on verified endpoints.
3. Roll back by restoring the previous client policy or version. Old readers must ignore unknown checkpoint versions. Keep saved messages and existing Keeper history intact. No store migration or deployment is part of this change.
