## MODIFIED Requirements

### Requirement: Application messages preserve their transport semantics

The relay SHALL preserve application message type, content, order, and message boundaries in both directions. It SHALL support valid fragmented messages and any extensions it negotiates without confusing control frames with application data. Reframing, masking, and compression on individual legs are transport details, not byte-for-byte wire transparency. Only the separately enabled Responses turn heartbeat MAY inspect bounded envelope metadata and add a neutral downstream message. The relay SHALL NOT parse prompt history, discard pipelined data, synthesize model or lifecycle events, merge messages, replay a request, reconnect an interrupted session automatically, or alter model/session selection.

#### Scenario: Multi-turn and pipelined input
- **WHEN** several application messages arrive while a preceding turn is still active
- **THEN** their bytes and ordering are retained or backpressured until delivery
- **AND** none is consumed as disposable keepalive data

#### Scenario: Binary and fragmented messages
- **WHEN** valid text or binary messages contain fragmentation and interleaved control frames
- **THEN** the peer receives the same application messages and control frames do not appear as extra business events

#### Scenario: Large supported prompt
- **WHEN** the client sends a message larger than 32 KiB but within the approved deployed message-size limit
- **THEN** the proxy does not reject it because of a library default read limit

## ADDED Requirements

### Requirement: Responses WebSocket turn heartbeat

When enabled on `/responses`, `/v1/responses` and `/backend-api/codex/responses`, the proxy SHALL send `{"type":"keepalive"}` as a downstream text message after each 25 seconds of event silence during a recognized active turn, starting after forwarding `response.create`. Each real downstream event SHALL reset the idle interval. Eligibility SHALL NOT depend on client version, User-Agent, a special header or a client change. The default SHALL be off. The option SHALL NOT change control Ping/Pong, authentication, HTTP/SSE behavior, other WebSockets or retry policy. No heartbeat SHALL contain a response ID, sequence number, usage or content.

#### Scenario: Long first-frame wait
- **GIVEN** a supported Responses WebSocket with the feature enabled and a client that tolerates neutral messages
- **WHEN** the upstream accepts one create and stays silent for 343 seconds
- **THEN** the client receives repeated neutral messages during the wait and subsequently receives the real response in order
- **AND** the upstream receives one create and no proxy heartbeat or replay

#### Scenario: Silence after the first event
- **WHEN** a real `response.created` or output event is followed by 25 seconds of silence before termination
- **THEN** a neutral heartbeat is delivered without modifying the next event, its sequence, or the response state
- **AND** frequent real events suppress heartbeats

#### Scenario: Turn boundaries and races
- **WHEN** there is no active turn, a terminal event (`response.completed`, `response.failed`, `response.incomplete`), cancellation, an error, or closure occurs
- **THEN** the proxy stops sending application heartbeats for that turn without inventing a terminal event or closing a reusable connection
- **AND** no scheduled heartbeat can follow that terminal event or leak into another turn

#### Scenario: Late rejection
- **WHEN** the first upstream message is an error after one or more heartbeats
- **THEN** the relay forwards it unchanged and does not retry, hide its status or report success

#### Scenario: No eligible wait
- **WHEN** the feature is off, the path is unrelated, or the bounded inspection cannot establish a valid active turn
- **THEN** no application heartbeat is added and the original message is forwarded unchanged

#### Scenario: Backpressure and observability
- **WHEN** a large, fragmented or compressed message overlaps a timer tick
- **THEN** the proxy preserves complete message boundaries without a full-message copy or backlog of scheduled ticks
- **AND** synthetic counts are separate from real application messages, with no payload or credentials logged
