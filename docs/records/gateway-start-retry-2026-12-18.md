# Partial OpenRC startup after an LXC update — 2026-12-18

Times are UTC. At 22:30:22 on December 17, the guest auto-updater requested a reboot. OpenRC reported two Compose retries and a final failure at 22:37:33. The Tailscale prerequisite succeeded. Five ingress services remained exited: the SSE proxy, its relay to APISIX, APISIX, the tunnel relay and cloudflared. The failing Compose dependency was not captured. No OOM was recorded on the five containers.

At 05:49:14–05:49:41 on December 18, a reviewed OpenRC start brought up the five original containers. The other 45 start times and all IDs were unchanged. Exact client interruption was not measured.

At 05:58:05–05:58:10, replaced only `/etc/init.d/ai-gateway` with the [bounded startup retry](../gateway-health-and-recovery.md#incomplete-compose-startup). Host port samples at 05:57:44, 05:57:54 and 05:58:04 were zero; these do not measure tunnel traffic. Protected original copies were retained on the host and controller. To roll back, restore `boot-retry-20261218/before` from the protected operations state directory as root, mode 0755, and run `sh -n` before the next start.

- The previous script failed the late-success fixture. Both local and Alpine shell tests passed for normal and delayed success, exhaustion and both maintenance locks.
- Compose dry-run proposed no changes. All 50 container identities and start times remained unchanged. The tunnel reported two ready connections, and the public unauthenticated model-list probe returned the intended opaque 404 instead of 530. Recovery remained active and the transaction closed.
- No live reboot, forced failure, temporary credential or inference request. A future scheduled boot is the remaining end-to-end check.
