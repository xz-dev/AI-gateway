## Context

See [proposal](proposal.md) and the earlier [transport plan](../resume-responses-across-transports/design.md). Keeper's `background.go` already separates an upstream task from a reader, stores complete events, follows live output and handles retrieval and cancel. `ws_native.go` currently couples upstream lifetime to the client socket. In `keeper.go`, `ownerOf` returns a common owner in single-upstream mode. Neither a valid billing credential nor a known response ID proves ownership of one sibling's active task.

The plugin already distinguishes `WS/full` from `WS/continuation` for *new* turns. Neither label means an interrupted turn can be retrieved. The [OpenAI background contract](https://platform.openai.com/docs/guides/background) supplies the GET shape; [WS continuation](https://platform.openai.com/docs/guides/websocket-mode) supplies history, not an attach operation. Foreground retention is a negotiated gateway extension, not an assumption about arbitrary providers.

## Goals / Non-Goals

**Goals:** Survive a client network switch after the first valid response identity, including when Pi retries after the original plugin invocation exits. Preserve one execution and the exact event boundary while it is recoverable. Keep both plugin entry points equivalent.

**Non-Goals:** No automatic conversion to `background:true` or forced storage. No pre-ID reservation, upload resumption, recovery of a terminated provider stream, durable client state, new WS event type, change to `pi-retry`, or relaxation of history-prefix validation. No changes to production during planning.

## Decisions

### 1. Bind an operation before allowing retention

Use an explicit, disabled-by-default capability for trusted gateway origins. Require positive negotiation before relying on retention. On a supported HTTP create or WS upgrade, bind an ephemeral, unguessable per-operation secret to the authenticated principal and endpoint. Use a dedicated negotiated WS connection for a retained turn in v1 so a socket-level credential cannot authorize a later unrelated create. Preserve ordinary socket reuse outside this mode. Pass the proof on authorized same-origin retrieval and cancellation only. Strip it before forwarding to providers; never put it in a URL, public response ID, history, diagnostic or log. Reject redirects. Verify that the actual ingress and SDK expose and protect the negotiation; keep the feature off if they cannot. This trades connection reuse for isolation without inventing a `response.resume` frame.

The extension needs an authoritative retry relation from the host: a stable logical call identity plus a retry indication bound to the same run, branch, session, endpoint and credential. Verify this on stock Pi and the fork before enabling cross-call recovery. A payload hash, session ID, last assistant error or `previous_response_id` alone is insufficient. A tool-result turn, compaction, parallel summary, fork, manual duplicate prompt or credential rotation cannot claim another operation. If a host lacks the relation, limit support to same-invocation recovery and report the limitation, not full acceptance.

### 2. Keep the producer, not the old socket

Separate the Keeper-owned producer and bounded event journal from the replaceable reader. Retain the original HTTP stream or dedicated upstream WS leg to the bridge, not a second provider request. Use the existing complete-event spool and live-follow path where compatible. Start recording before exposing the first event, preserve one stable response ID and a contiguous sequence across both transports, and expose recovery only once the client accepted an ID and cursor. Never use a completed checkpoint as live task state. The keepalive proxy still tears down its own disconnected legs.

On unexpected loss of the last reader, set a monotonic deadline at detach + 300 seconds. While detached, journal new events and the genuine terminal, including an error. Completion does not renew the deadline. A failed lookup, repeated outer invocation or GET that makes no acknowledged progress cannot extend it. A successful live handoff fences the previous reader; a later independent loss starts a new window after confirmed progress. Serialize attach, cancellation, terminal publication and expiry per operation. At the deadline, reject new claims, cancel any still-running detached producer and free retained data. Do not lengthen provider or caller deadlines. Explicit user cancellation tombstones the operation locally, stops waits, and requests authorized upstream cancellation immediately; if offline, Keeper expiry is the backstop. Distinguish user abort from disposal of one failed attempt.

### 3. Two consumers, one execution

For an intact parser use `GET /v1/responses/{id}?stream=true&starting_after=N`, where N is the last complete accepted event, not a byte count. Discard partial framing and ignore verified duplicates. Reject gaps and changed IDs. Keepalives are not events in the journal. Explicit SSE stays HTTP. Auto WS may use HTTP for this response only; do not upgrade mid-stream. Strict WS never switches to HTTP and is not eligible for the v1 HTTP recovery path.

After a failed call, keep only a bounded process-local pending record: operation binding, proof, response ID, expiry, accepted cursor, delivery and tool-effect watermarks. No session-file serialization. A verified outer retry claims it atomically **before** checkpoint selection. A new parser needs the entire event prefix: GET with `stream=true` and no `starting_after`, not `starting_after=0`. Rebuild silently through the acknowledged prefix and deliver only the unseen suffix. Match progress against the original visible transcript and committed tool-call identities; do not assume the host retained partial content. Fence stale callbacks. If presentation or tool ownership cannot be reconciled, stop rather than executing an ambiguous effect. Emit one terminal result and account for usage once. A partial tool argument is never executable.

### 4. Keep the two retry layers independent

Within each plugin invocation share at most three additional recovery attempts across transport paths, with 1/2/4 second bases and one bounded jitter sample per scheduled wait. A later Pi retry is a new invocation, not a new generation while an eligible pending record exists. Its first operation is retrieval. No new polling loop or recursion. Pi and `pi-retry` retain their existing decision whether and when to call again. If the host stops retrying, the gateway still cleans up.

Example: lose the connection after event 42, exhaust the plugin waits, switch networks, and receive an outer retry at +90 s. Reconstruct from event zero, suppress effects through 42, then consume 43 onward, even if generation finished at +60 s. If the first eligible retry arrives at +301 s, invalidate the old handle and start a new generation automatically, using a compatible completed parent or full local history. Never append a new generation to partial output or re-execute committed tools. Expiry is not a timer that starts a request by itself. Unreachable service, authorization denial, an unknown ID, restart and explicit upstream errors are not authoritative expiry; report them accurately. Use a local monotonic deadline as well as the server's authoritative expiry, not an arbitrary HTTP 404. Before the first ID retain existing behavior and its uncertain-delivery risk.

## Risks / Trade-offs

- **Cost during absence or after expiry** → bound orphan lifetime and retain upstream deadlines. A slow cancellation or pre-ID retry can still incur duplicate cost; do not guarantee exactly-once provider billing.
- **Retention pressure and privacy** → reserve finite global and per-principal active-task, byte and reader limits before opt-in. Charge encoded event bytes and metadata. Never silently evict an acknowledged prefix. Refuse new retention or explicitly terminate an over-budget task, clean up and record only aggregate reasons. Keep the foreground grace separate from history TTL and existing background settings.
- **Mixed versions and restarts** → advertise only verified capability combinations. Process exit forgets pending state; Keeper restart invalidates live tasks. A restarted client cannot recover via session history. No unsupported provider gets a private header.
- **Real upstream loss** → an upstream `stream_read_error`, `request_timeout` or premature EOF without a valid terminal is not a recoverable client detach. Surface the failure without a synthetic completion or bridge retry.

## Migration Plan

1. Establish identity, replay safety and resource bounds in isolated fixtures first. Stop if stock host hooks cannot distinguish the retry or the gateway cannot isolate owners. Keep nonparticipating clients unchanged.
2. Verify Keeper and the companion plugin separately and together with capability off and on. Review the bounded limits, auth scope, cancellation behavior and interruption window before any production change.
3. Enable only for an approved limited scope. Observe aggregate attaches, rejected claims, expirations, bytes, cancellations and duplicate side-effect counters. On failure stop new admissions, allow outstanding tasks to drain within their existing limits or explicitly cancel them, and restore the prior configuration and pinned image using a fresh approved rollback. Never replay a create as part of rollback.
