## Context

The pinned `ai-sse-keepalive-proxy` terminates both WS legs when control Ping is enabled. Pi 1.10.0 does not expose control Ping to the Responses iterator. In a scaled loopback test, four Pongs could not keep a 550 ms client waiting until 1380 ms. Periodic application keepalives let the same client receive the real completion or the real error with one request.

## Goals / Non-Goals

Keep unchanged clients waiting through startup and mid-turn silence. Do not modify the client, Keeper, bridge, HTTP/SSE, provider transports, timeouts, billing, retries or routing. An application heartbeat is not evidence that inference is making progress and cannot speed up the provider.

## Decisions

- Follow [OpenCode's documented Responses WS behavior](https://github.com/anomalyco/opencode/blob/f42d8a81d8ea5dae011e3d0b71b0e7e48208dc5c/services/site/src/docs/content/console/api/responses-websocket.mdx#L182-L195): during a turn, after 25 seconds without another event, send exactly `{"type":"keepalive"}` downstream. No sequence, usage or response ID. Do not copy its unrelated connection limits. This is not an OpenAI guarantee.
- Alternatives: [CPA](https://github.com/xz-dev/CLIProxyAPI/blob/fe7139b/sdk/api/handlers/openai/openai_responses_websocket.go#L217-L241) and [codex2api](https://github.com/james-6-23/codex2api/blob/c5f0b276429130f336ab5c5765594893a8ef94ba/proxy/downstream_ws_keepalive.go#L19-L30) use control Ping, which already works here. [codex-lb](https://github.com/Soju06/codex-lb/blob/23486ad0d0cc20e668065a757e88c363e42a8812/app/modules/proxy/_service/websocket/mixin.py#L7059-L7115) uses `codex.keepalive` for pre-created Codex requests and a visible response ID for progress. Do not inject either into generic Responses. [OmniRoute SSE](https://github.com/cheaper-inference/OmniRoute/blob/75cc6eb1b9a5a4f1848dc422ec18eeab2ab4391d/open-sse/utils/sseHeartbeat.ts#L31-L52) is not a WS precedent. A fabricated progress event previously broke SDK lifecycle validation here.
- Keep a single operator enable/disable switch, off by default. Require the existing terminated WS mode. No User-Agent filtering or caller handshake change. Preserve the fixed route and control Ping loop. Only the documented Responses paths participate.
- Track a single unambiguous active turn, not a request queue. Inspect only bounded top-level metadata during streaming relay. Do not buffer entire messages, log bodies or reimplement fragmentation or compression. If a message cannot be classified safely, stop injection and forward unchanged. A large `response.create` with a leading type must work without a new body limit.
- Serialize client-bound messages at whole-message boundaries. Arm after successful forwarding of a create. Prevent a late arm if a response already arrived during the upload. Reset the 25-second timer on real events and on an emitted heartbeat. Disarm on termination, error, cancellation, ambiguous overlap, disconnect or shutdown. Suppress stale ticks, never queue them or suppress application data. Keep synthetic counters separate. Do not alter upstream deadlines or initiate retries.

## Risks / Trade-offs

- Some SDKs reject unknown event types or assume the first event commits a turn. Default off; gate release on actual parsing, late 504 and cancellation tests. There is no universal compatibility claim. No synthetic `response.*` events.
- Keeping a client connected longer can reveal real upstream timeouts. Keep existing bounded service budgets and ensure client cancellation still reaches the upstream. Do not convert an error into a successful completion.

## Migration Plan

Use local fixtures before publication. Live activation needs a separate approved proxy-only rollout and rollback plan. Disable the option to restore transparent WS behavior; check control Pings remain and no application heartbeat is emitted. No deployment is authorized by this design.
