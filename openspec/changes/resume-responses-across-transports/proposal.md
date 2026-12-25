## Why

A Responses disconnect can lose a running generation or cause a second one when the client resubmits. Users need the same recovery behavior in SSE-only mode and when auto mode changes transport, without attaching a fork to its parent's live work.

## What Changes

- Separate starting a turn, reattaching to its existing response, and starting a later turn from confirmed history. Use one logical operation per creation across transports, not one per socket.
- Start with supported background SSE retrieval. Assess Keeper retention for ordinary foreground SSE and WS. Use standard Responses GET for eligible replay, including after WS loss. Do not assume an in-flight response can be moved to a new WS.
- Plan automatic WS-to-SSE fallback and later SSE-to-WS recovery without changing explicit transport choices. A transport change must not itself create a second inference.
- Give one recovery owner up to three quiet, cancellable attempts with 1/2/4-second backoff plus jitter. Preserve real errors. Return exhausted network failure to Pi for its separate retry decision.
- Protect forked and concurrent operations. Investigate authenticated recovery before a response ID arrives as a separate capability, not a standard OpenAI guarantee.

## Capabilities

### New Capabilities

- `responses-generation-recovery`: transport-independent identity, response retrieval, recovery boundaries and session isolation.

### Modified Capabilities

None. Proxy keepalive, message integrity and the existing explicit SSE contract stay separate.

## Impact

Proposed integration points: Keeper, the OpenAI API extension and downstream Pi's Responses transport and retry owner. Verify the Bridge lifecycle before assuming a disconnected task survives. No changes to normal proxy forwarding, upstream routing, the official Pi distribution or unrelated APIs. This is a plan, not approval to change storage policy, enable new endpoints, publish, install or deploy.
