# Cloudflare Tunnel auto transport trial — 2026-12-24 UTC

The approved `cloudflared`-only component transaction ran from 00:18:14 to 00:20:13. Three preflight samples ten seconds apart showed two established HTTP/2 edge connections each and 5/6/7 origin connections. The preview changed only `TUNNEL_TRANSPORT_PROTOCOL` from `http2` to `auto` in the private Compose override. The image stayed unchanged; 49 neighboring containers retained their identities. The temporary private render dependency was removed.

The replacement started at 00:19:43. It selected QUIC and registered both connections at 00:19:50 and 00:19:51. Both destinations and start times matched UDP 7844 flows via the existing transparent proxy and the same outbound node. No proxy or firewall rules changed. At readback `/ready` returned 200, two connections were active, restart count was zero, and the tunnel reported five requests and zero request errors. The actual interruption was not measured. No paid inference was generated.

This proves QUIC connectivity, not improved hourly stability. Compare simultaneous disconnects and re-registration times across subsequent hourly windows. Auto may fall back to HTTP/2. To revert, preview the guarded `cloudflared` rollback against the saved transaction snapshot and obtain a fresh approval before recreating only that connector.
