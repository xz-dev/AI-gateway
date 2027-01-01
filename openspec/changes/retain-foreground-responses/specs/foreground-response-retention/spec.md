## Purpose

Let a client recover a foreground Responses generation after a network switch, including when the agent retries in a new invocation. Keep the recovery window bounded and prevent duplicate output, accounting and tool effects.

## ADDED Requirements

### Requirement: Recovery requires explicit support and a valid response identity
The client and gateway SHALL opt in only for compatible foreground streams with authorized retention. They SHALL preserve caller storage and background choices. A response ID alone SHALL NOT enable recovery.

#### Scenario: No agreement or incompatible storage
- **WHEN** either side lacks support, retention is disabled, or the caller specifies `store:false`
- **THEN** the request uses existing behavior without foreground retention, forced storage or a background conversion
- **AND** explicit background requests retain their separate replay behavior

#### Scenario: Disconnect before the first valid identity
- **WHEN** a queued or sent create loses its connection before the client accepts a valid response ID and sequence
- **THEN** the client applies existing delivery-aware rules without foreground retrieval or an admission query
- **AND** an upload, a missing first event or WS close 1006 does not prove non-execution

### Requirement: A detached generation survives for a bounded interval
Keeper SHALL retain the original upstream execution and complete events for 300 seconds after the last reader disconnects unexpectedly, subject to cancellation, existing deadlines and resource limits. Failed retries and offline completion SHALL NOT reset the window.

#### Scenario: Completion during a network switch
- **WHEN** an eligible client disconnects, generation finishes at +60 seconds and the client reclaims it at +90 seconds
- **THEN** the client can read the missing events and original terminal with exactly one upstream create

#### Scenario: No successful return
- **WHEN** a detached task receives only failed claims through +299 seconds
- **THEN** an authorized claim before expiry remains eligible
- **AND** at +300 seconds Keeper rejects further claims, cancels any still-detached producer and releases retained data

#### Scenario: Live handoff wins before expiry
- **WHEN** a new reader resumes live delivery and makes confirmed progress before expiry
- **THEN** the stale reader and old timer cannot publish events or cancel the active reader
- **AND** a later independent disconnect starts its own 300-second window

### Requirement: Retrieval preserves transport and event boundaries
The client SHALL retrieve only the original response from the authorized origin. Explicit SSE SHALL remain HTTP. Auto WS SHALL permit HTTP retrieval of that response. Strict WS SHALL NOT use HTTP recovery. No retrieval SHALL create a generation.

#### Scenario: Interrupted event on SSE or auto WS
- **WHEN** the same parser accepts events through 42 and loses part of 43
- **THEN** it discards the fragment and requests `GET /v1/responses/{id}?stream=true&starting_after=42`
- **AND** it ignores verified duplicates and keepalives, accepts complete event 43 once and advances only on contiguous accepted events

#### Scenario: Invalid replay
- **WHEN** retrieval redirects, changes response ID, skips an event or conflicts with an accepted event
- **THEN** the client stops that retrieval without forwarding credentials elsewhere, advancing across the fault or fabricating success

#### Scenario: Strict WS loses a connection
- **WHEN** strict WS disconnects after partial output
- **THEN** the client preserves the interruption and partial result without HTTP retrieval or a replacement create within that invocation

### Requirement: Only the original operation can reclaim a response
Retrieval and cancellation SHALL require a valid authenticated owner and independent operation proof. The client SHALL bind pending state to endpoint, credential, session, branch, run and logical operation. It SHALL keep this state only in process memory.

#### Scenario: Same key or identical prompt
- **WHEN** a fork, concurrent turn, summary or manual repeat shares credentials, history or input with a pending operation
- **THEN** it cannot inherit the pending handle, reader, cursor, timer, retry budget or cancel authority
- **AND** a fork can reuse only compatible completed history

#### Scenario: Unauthorized access or lost state
- **WHEN** a different principal presents an ID, proof is missing, credentials change or a process restarts without the binding
- **THEN** no retained output or control is granted on that basis, including in single-upstream mode
- **AND** no session file, history checkpoint or diagnostic supplies a recovery secret

### Requirement: Outer retries reconstruct without duplicate effects
On a proven retry of the same pending operation the client SHALL attempt retrieval before selecting history for a new create. A fresh parser SHALL reconstruct the response from its first event and reconcile previously delivered effects before publishing new ones.

#### Scenario: New invocation after partial tool arguments
- **WHEN** Pi retries at +90 seconds after the previous parser accepted reasoning, text and part of a tool call through event 42
- **THEN** the new parser retrieves `?stream=true` without `starting_after`, including event zero, and rebuilds through 42 without repeating visible output
- **AND** only one reader delivers the suffix, one terminal and one usage total, and the complete tool call executes at most once

#### Scenario: Uncertain retry identity or tool ownership
- **WHEN** the host cannot prove the retry relation or cannot reconcile previously committed effects
- **THEN** the client does not guess from request equality or execute an ambiguous tool, and reports unavailable cross-call recovery

### Requirement: Recovery attempts and automatic replacement have separate owners
The plugin SHALL own at most three additional recovery attempts per invocation across all paths. Each scheduled wait SHALL use a 1, 2 or 4 second base in order plus one jitter sample of 0–500 ms. Pi and `pi-retry` SHALL retain their outer retry policy.

#### Scenario: Short budget expires first
- **WHEN** three recoveries fail before the grace deadline
- **THEN** the plugin returns one failure to Pi and retains eligible pending state without a second retry loop
- **AND** a subsequent eligible outer invocation starts with retrieval, not a new create

#### Scenario: Automatic regeneration after expiry
- **WHEN** the next eligible outer retry arrives after the 300-second window, even after partial output
- **THEN** the client discards the expired handle and automatically starts a distinct generation without asking the user
- **AND** it uses a compatible completed parent or valid full history, never appends to the interrupted generation and never repeats a committed tool effect
- **AND** expiry alone starts no request

### Requirement: Cancellation and genuine failures remain distinct from disconnection
The system SHALL stop recovery on intentional cancellation, caller deadline or definitive upstream failure. It SHALL NOT equate authorization errors, unknown IDs, protocol errors or lost server state with expiry.

#### Scenario: User cancels while disconnected
- **WHEN** the user cancels during a wait or detached interval
- **THEN** local waits and future claims stop immediately and the client requests authenticated cancellation if reachable
- **AND** an unreachable detached task remains subject to cleanup, not automatic regeneration

#### Scenario: Provider fails while client is away
- **WHEN** upstream returns an error, failed or incomplete terminal, or ends prematurely
- **THEN** the reader receives the original failure or an explicit truncation failure, without synthetic completion or a replacement by the gateway

#### Scenario: Retention limits or restart prevent replay
- **WHEN** finite per-owner or global task, byte or reader limits prevent retention, or Keeper loses the journal
- **THEN** the gateway refuses retention or reports it unavailable without silently dropping a prefix or exposing another task
- **AND** the client does not treat this failure alone as evidence of expiry
