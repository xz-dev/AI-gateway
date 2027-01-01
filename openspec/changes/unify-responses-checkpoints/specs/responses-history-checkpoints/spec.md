## Purpose

Reduce repeated history uploads for new Responses turns by reusing the longest compatible completed prefix on the active branch, independently of whether the client streams over HTTP or WebSocket.

## ADDED Requirements

### Requirement: Completed turns retain independent history references
The client SHALL preserve the response ID and verification metadata of every eligible completed assistant turn. It SHALL NOT treat an incomplete response, a bare ID or an unknown history boundary as a reusable checkpoint.

#### Scenario: Two successful turns followed by one without an ID
- **WHEN** A completes with a stored response ID, B completes a tool call using A as parent, and C completes without an ID
- **THEN** A and B remain independently selectable and B represents the entire history through B, not just its uploaded delta
- **AND** C does not acquire a fabricated ID or erase either checkpoint

#### Scenario: Interrupted or unverified response
- **WHEN** a turn fails, is cancelled, ends before its required terminal or lacks evidence of a complete stored prefix
- **THEN** that turn cannot supply a new portable checkpoint even if a response ID appeared earlier

### Requirement: The longest eligible ancestor supplies an exact delta
For a new generation the client SHALL select the longest verified prefix among eligible active ancestors with a nonempty remaining input. The selected parent and suffix SHALL reconstruct the full target-model input in the same order, without missing or repeated items.

#### Scenario: Missing and stale descendants
- **WHEN** A and B match, C has expired, D has no checkpoint and all intervening history is complete
- **THEN** the next create references B and includes exactly the items after B, including C and D
- **AND** selection sends no speculative requests for A, C or D

#### Scenario: Tool results cross the parent boundary
- **WHEN** B ends with a tool call, its result follows B, and the suffix also contains another complete tool-use round
- **THEN** the delta includes each required result and intervening call once with the correct call IDs and order
- **AND** constructing or expanding the delta does not execute any tool

#### Scenario: Incomplete boundary or empty delta
- **WHEN** the proposed prefix ends inside a reconstructed assistant output, requires an unverifiable opaque item, or leaves no new input
- **THEN** the client rejects that candidate and never sends a truncated or empty automatic continuation

### Requirement: New-turn settings do not substitute for historical content
On an endpoint verified to expand history independently of current settings, the client SHALL preserve current request parameters. It SHALL NOT reject an otherwise compatible prefix solely because model, reasoning effort, tool definitions, tool choice, top-level instructions, sampling, output limit or service tier changed.

#### Scenario: Only generation settings change
- **WHEN** an eligible turn changes any one of those settings and the encoded prefix remains identical
- **THEN** the client continues from the matching checkpoint and sends the new setting rather than inheriting the old value

#### Scenario: Model switch transforms only recent history
- **WHEN** encoding for the target model removes a reasoning block or changes a tool-call ID after A but before B
- **THEN** the client rejects B and selects A if A is the longest remaining compatible prefix
- **AND** the suffix uses the target model's transformed history, not the incompatible original items

#### Scenario: Historical content is edited or compacted
- **WHEN** a historical system message, tool call, result or other encoded item changes, or compaction replaces the prefix
- **THEN** no checkpoint covering the changed representation is reused without a new exact match
- **AND** if none matches, a complete local history is sent in full rather than combined with a stale parent

### Requirement: Branch and authority boundaries constrain selection
The client SHALL restrict reuse to the active ancestry and compatible endpoint, credential, account and history scope. It SHALL preserve caller-owned references, cache exclusions and storage directives.

#### Scenario: Fork, rollback and concurrent work
- **WHEN** a branch forks from A, a sibling completes B or a late summary finishes on another branch
- **THEN** the active branch can use A if compatible but cannot select B or the summary from outside its ancestry
- **AND** a rollback excludes abandoned descendants even if prompts are identical

#### Scenario: Endpoint or credential changes
- **WHEN** the endpoint, credential or account changes, or the destination lacks verified support for portable history
- **THEN** the client never sends a foreign or unverified cross-transport reference
- **AND** an unknown provider does not gain relaxed parameter matching by returning a response ID

#### Scenario: Storage and read eligibility differ
- **WHEN** policy permits reading an older stored parent but the new request sets `store:false`
- **THEN** the client preserves `store:false` and does not promote the new response to a portable checkpoint
- **AND** disabling checkpoint reuse or excluding the model prevents automatic parent selection

#### Scenario: Caller owns the parent
- **WHEN** the caller supplies `previous_response_id` and only a delta
- **THEN** the client preserves that parent and input, never substitutes an ancestor and never treats that delta as full history

### Requirement: SSE and WS share selection without changing transport intent
For a verified shared store, the client SHALL support SSE-to-SSE, SSE-to-WS, WS-to-SSE and WS-to-WS continuation. A reference known only to the original socket SHALL NOT cross a connection boundary.

#### Scenario: New turn uses explicit SSE
- **WHEN** a usable stored parent originated on SSE or WS and the next turn requests explicit SSE
- **THEN** one streaming HTTP POST carries the parent and exact suffix, with no WS upgrade or recovery GET

#### Scenario: New turn uses WS
- **WHEN** a usable stored parent originated on SSE or WS and the next eligible turn uses WS
- **THEN** one `response.create` carries the same parent and suffix the equivalent SSE request would select
- **AND** the result is consistent on a warm or new connection with the same verified history scope

#### Scenario: Only a socket-local reference exists
- **WHEN** the original connection closes or the client changes to SSE without a portable parent
- **THEN** the client uses a compatible stored ancestor or a valid full request, never the inaccessible socket-local reference

### Requirement: History repair does not duplicate execution
Selection SHALL NOT replace same-response recovery, introduce a retry loop or authorize generation after uncertain delivery. Repair SHALL respect existing budgets, cancellation, deadlines and full-history safeguards.

#### Scenario: Definitive parent rejection
- **WHEN** the endpoint explicitly rejects an automatically selected parent before execution and existing repair policy permits a full request
- **THEN** the client invalidates that reference and uses the complete baseline within the existing repair limit, without trying a series of remote parents
- **AND** if the baseline is incomplete, the client surfaces the error without sending an incomplete replacement

#### Scenario: Pending response or uncertain delivery
- **WHEN** a call is recovering an existing generation, delivery is uncertain, or the request already produced output
- **THEN** the checkpoint selector does not initiate another create or treat a transport error as a rejected parent
- **AND** changing the model or tools cannot claim an interrupted response as a new turn's history

### Requirement: Selection is observable without exposing session data
The client SHALL report actual create mode and selection results in `/provider-info` without a new inference. Diagnostics SHALL exclude raw IDs, credentials, recovery proofs, headers, message content and tool data.

#### Scenario: Ancestor selected
- **WHEN** an HTTP create skips two recent assistant turns and sends a stored ancestor with a suffix
- **THEN** the display shows `SSE/continuation`, relative ancestor distance 2, candidates checked, matched and remaining item counts, and full versus sent input bytes when known
- **AND** the equivalent WS create shows `WS/continuation`

#### Scenario: Full request or recovery
- **WHEN** a local miss or permitted repair sends a full request
- **THEN** the display shows `SSE/full` or `WS/full` with a bounded reason and identifies unavailable measurements as unknown
- **AND** only actual same-response reads use a recovery label, never ancestor selection or a new create
