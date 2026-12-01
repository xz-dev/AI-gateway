# Responses WebSocket failures: pin the production tunnel to HTTP/2 — 2026-11-28

**Scope:** the production `cloudflared` connector only. Client transport, keeper, bridge, keepalive, model routing and public Compose defaults are unchanged. All times are UTC.

## Incident and recovery

- 14:07–14:37: seven local Pi sessions recorded 26 Responses WebSocket idle timeouts and six abnormal closes (1006), across two models. Connection-level correlation on the gateway found 26 affected-session connections with no upstream application frame recorded by keeper; all 26 had unconfirmed downstream pings. A session ID survives reconnects, so these are not 26 positively identified failed requests.
- 15:06:21: all four cloudflared connection indices logged QUIC stream timeouts (`no recent network activity`). That minute the local clients recorded eight 1006s and 27 errors reporting HTTP 502. The [existing recovery guard](cloudflared-bounded-recovery-2026-11-25.md) observed three failed `/ready` probes (503) and restarted the connector at 15:07:37. Keeper, keepalive and bridge continued running.
- 15:07:54: after a further QUIC timeout, the connector switched to HTTP/2. All four edge connections registered by 15:07:59. Between 15:08:00 and the start of the approved operation at 15:27:10, local provider metadata recorded 218 tool-call turns and 20 final replies, with no idle timeout or 1006 among attempts started and completed in that interval. Ten sessions with earlier failures had successful turns.

This establishes a tunnel outage and recovery. The earlier five-minute stalls did not have per-attempt, edge-to-origin tracing. Do not assign every earlier stall to QUIC or infer a keeper data-integrity bug from a close-time UTF-8 error. The isolated production-version keeper/bridge/keepalive control passed 20 short cases and 68 turns on four reused connections using valid synthetic text and a mock upstream. Every request digest and terminal event matched. A separate normal-broadband control constrained only the client link (9 Mbit/s, measured 80 ms RTT). Node and Bun each passed 20/20 turns, including approximately 1 MiB inputs on both routes and a cached continuation. This was not a test of the public tunnel.

## Approved change and verification

The deployed cloudflared 2026.11.2 [defines `TUNNEL_TRANSPORT_PROTOCOL` for its protocol flag](https://github.com/cloudflare/cloudflared/blob/2026.11.2/cmd/cloudflared/tunnel/subcommands.go#L145-L151). The guarded `component=cloudflared` check showed exactly one effective environment change: `TUNNEL_TRANSPORT_PROTOCOL=http2`. The operator approved an immediate cutover, accepting interruption to public streams.

- Apply window 15:27:10–15:28:38. Recreated the connector at 15:28:21 using the existing image. It started **directly** on HTTP/2, without QUIC negotiation. First edge registration 15:28:23; all four registered by 15:28:27; loopback `/ready` returned 200.
- The transaction verified 47 protected containers unchanged. Two local 1006s and three other client errors were recorded during cutover (15:28:20–23). Exact end-to-end unavailability was not measured.
- The private controller override matches the deployed override. A fresh default-source `--check --diff` returned `config_diff: false`, `environment_changes: []`, `failed=0`. Temporary candidate copies of private Compose/environment files were removed after verification.
- At 15:31:23, 26 local turns that started after all four registrations had completed, including turns in six previously failing sessions. The concurrent gateway check recorded 132 completed WS turns with status 200. These counts describe different populations; they are not a request-by-request join.

## Thirty-minute follow-up

For a like-for-like comparison, group local attempts by **start time** and allow five minutes after each window for an end record. This differs from counting error messages emitted inside a window.

| Start window (UTC) | Completed tool/final turns | 300 s WS idle | WS 1006 | Other errors | Aborted |
| --- | ---: | ---: | ---: | ---: | ---: |
| 14:07:15–14:37:15, before | 74 | 23 | 6 | 0 | 1 |
| 15:28:28–15:58:28, HTTP/2 pinned | 249 | 0 | 0 | 2 upstream HTTP 502s | 1 |

Of six sessions with a target failure in the before cohort, five had recorded outcomes after the change: 170 completed turns and one abort. The sixth had no recorded outcome in the second cohort. Terminal records cannot enumerate attempts still in flight. The connector had four HTTP/2 registrations, no logged tunnel termination or protocol fallback through 16:03:28, and the same start time at readback. No further production change was made for this check.

## Reversal and follow-up

To return to automatic protocol selection, preview the guarded cloudflared rollback, review its digest and interruption window, then apply only the approved rollback and reconcile the private controller override. Do not restart the gateway stack. An HTTP/2 pin intentionally removes automatic fallback to QUIC; confirm TCP edge reachability when troubleshooting future connector failures. If the idle symptom returns while HTTP/2 registrations remain healthy, distinguish it from this outage using the failing session, attempt time, ingress receipt and first upstream event before changing timeouts.
