## Purpose

Let a Responses client recover a retained generation after a network interruption without mixing concurrent sessions, repeating model work or replaying tool effects.

## ADDED Requirements

### Requirement: One identity per generation, independent of transport

A client SHALL distinguish a logical create operation from each transport attempt, a stored history parent, a connection lane and the current server response. Reattachment SHALL retain the same operation and response identities. Each new generation SHALL use a fresh operation identity. Neither a matching payload nor a parent, session, socket, request trace or lane ID alone SHALL establish delivery or ownership.

#### Scenario: Two forks share a confirmed parent
- **WHEN** two forks with identical input and the same credentials start from the same confirmed parent
- **THEN** each gets independent live operation state and a distinct generation
- **AND** neither can read, cancel or advance the other's live response through recovery

#### Scenario: Concurrent calls share a session
- **WHEN** a foreground turn and a summary run concurrently or a late event arrives after a branch switch
- **THEN** only the owning call can deliver its events or commit its checkpoint
- **AND** a fork inherits no active subscription, timer, cancellation handle or cursor

### Requirement: Transport selection does not create a second generation

Explicit SSE SHALL stay HTTP-only, including full-context requests. Explicit WS SHALL NOT silently downgrade. Auto mode MAY use a different transport before dispatch or after a definitive, eligible rejection. After dispatch, transport recovery SHALL only read the same generation where supported. A subsequent turn MAY choose another transport and a verified history parent. A new create SHALL NOT be described as a continuation of an interrupted output stream.

#### Scenario: SSE-only request loses its stream
- **WHEN** the user selects SSE and a recoverable stream disconnects
- **THEN** the client makes no WS upgrade, repeats no POST and retrieves the same response over HTTP

#### Scenario: WS to SSE before and after send
- **WHEN** auto mode selects HTTP after a failed WS upgrade before dispatch
- **THEN** the original operation can use one HTTP create with no previously submitted WS create
- **WHEN** an already dispatched WS operation disconnects and its generation is retrievable
- **THEN** the client uses GET for the same response, not a new POST or WS create

#### Scenario: SSE to WS upgrade
- **WHEN** auto mode becomes eligible for WS while SSE is delivering or recovering a response
- **THEN** it finishes that response over SSE and checks WS availability on a later real turn, without a speculative generation
- **AND** a confirmed parent is reusable only when identity, history, storage policy and endpoint support match

#### Scenario: WS reconnect and strict mode
- **WHEN** a socket dies before dispatch and the request permits a new WS connection
- **THEN** the new connection submits the operation at most once
- **WHEN** strict WS loses a sent request with no supported WS reattachment
- **THEN** it reports the transport failure without silently starting SSE or sending another create

### Requirement: Cursor recovery preserves complete events

For supported streams the client SHALL resume via `GET /v1/responses/{response_id}?stream=true&starting_after=N`, where N is the last complete stored event accepted by the existing consumer. The same parser and tool-call state SHALL survive reattachment. The client SHALL ignore duplicates already accepted and SHALL reject identity changes, invalid cursors and gaps. Comments, control frames and keepalives SHALL NOT advance the cursor. A terminal event SHALL stop recovery.

#### Scenario: Stream breaks inside a tool argument
- **WHEN** event 42 was accepted, part of 43 arrived and the connection dropped
- **THEN** retrieval starts after 42, discards the partial encoding and delivers complete 43 once
- **AND** text, tool arguments, usage and terminal events are not duplicated

#### Scenario: Missing state or a changed response
- **WHEN** retrieval reports expiration, missing state, a different response, or a gap in stored events
- **THEN** the caller receives the actual failure and no replacement inference is started by the recovery layer

### Requirement: A single bounded recovery owner hands failure to Pi

Exactly one owner SHALL coordinate eligible recovery inside a call. It SHALL make at most three additional attempts, waiting 1, 2 and 4 seconds respectively plus bounded jitter. The budget SHALL span transport changes and repeated interruptions. It SHALL respect cancellation and the remaining deadline. Exhausted transient failures SHALL reach Pi once as network errors, with delivery and output state separate from error presentation. A new model attempt is a distinct Pi policy decision, not an implicit part of recovery. Authentication, protocol and provider errors SHALL remain distinguishable from network failures.

#### Scenario: Third recovery succeeds
- **WHEN** two transient reattachments fail and the third succeeds
- **THEN** the user receives one continuous assistant response and Pi receives no intermediate terminal error

#### Scenario: Budget, cancellation and rejection
- **WHEN** three eligible recoveries fail or no safe recovery is available
- **THEN** the client returns one network failure for a transport interruption without any nested recovery loop
- **WHEN** cancellation, the deadline, a terminal event or a definitive error occurs
- **THEN** retries stop immediately and the original outcome is preserved

### Requirement: Recovery requires an authorized retained task

Keeper SHALL expose only proven recoverable tasks to authorized owners. Recovery SHALL NOT silently change foreground requests into background or stored requests. Any new retention SHALL be opt-in, bounded in duration, concurrency and bytes, and subject to explicit cancellation and cleanup. A pre-ID lookup SHALL NOT authorize a second create based on an absent record alone.

#### Scenario: No event before disconnect
- **WHEN** a partial upload and an accepted request both end with no response ID visible to the client
- **THEN** neither is presumed unsent; an authenticated, authoritative mapping may locate the original task, otherwise the network failure goes to Pi

#### Scenario: Unavailable or unauthorized replay
- **WHEN** the endpoint lacks the capability, the owner changes, or retention is unavailable
- **THEN** no unrelated task or cursor is selected, no privacy setting is weakened and the client cannot recover by guessing a response ID
