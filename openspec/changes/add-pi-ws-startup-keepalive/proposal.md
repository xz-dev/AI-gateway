## Why

Three Pi WebSockets closed at about 300 seconds with 19 successful Pongs each and no upstream application frame. A matching upstream request first responded after 343 seconds. Transport liveness alone cannot keep this client waiting for its first event.

## What Changes

- Add an operator-enabled, default-off [OpenCode-style turn heartbeat](https://github.com/anomalyco/opencode/blob/f42d8a81d8ea5dae011e3d0b71b0e7e48208dc5c/services/site/src/docs/content/console/api/responses-websocket.mdx#L182-L195) to the existing keepalive proxy for Responses WebSockets. When enabled, send directly regardless of client name or SDK version. Require no new client header, setting or binary.
- Send `{"type":"keepalive"}` downstream after 25 seconds without another event during an active turn, including before the first event. Do not assign a sequence number, change usage, send it upstream or simulate model activity. Preserve control Ping/Pong.
- Retain transparent relay for all other traffic, including unrecognized or ambiguous turns. Verify actual Pi delivery, late errors, cancellation and bounded memory with local fixtures.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `websocket-transport-keepalive`: allow one narrowly scoped exception to transparent message forwarding during active Responses turns.

## Impact

Runtime code, tests and operator instructions belong only to `services/middleware/ai-sse-keepalive-proxy`. No changes to Pi, the extension, Keeper, bridge, APISIX, AISIX, Sub2API, CPA, HTTP/SSE replay or retry policy. No production activation, image publication, timeout removal or new network dependency. Application heartbeats can change how an SDK handles a later error. Test this before release instead of assuming all clients ignore unknown messages.
