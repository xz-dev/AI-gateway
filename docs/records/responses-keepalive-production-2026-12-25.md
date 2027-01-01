# Responses keepalive proxy — production, 2026-12-25 UTC

The operator approved immediate proxy recreation and the 25-second Responses application heartbeat. The guarded production plan changed only the proxy image and `WS_RESPONSES_KEEPALIVE=true`. The deployment used the revised plan, not the earlier image-only preview.

- Source: `a008729bd2235f1177e5c64c79616d9c3f67a523` on `main`, image digest `sha256:059796944766067827053b49455c8b848542c7c4653ea428c68412d952042cc9`. Only the CI workflow differed from the reviewed maintenance revision. Main CI passed.
- Guarded run: 04:15:07–04:17:40; replacement started at 04:16:54. Three pre-window samples showed 4/4/4 established sockets and no queued bytes. These are not request counts. Actual interruption duration and interrupted requests were not measured.
- Docker health and explicit in-container healthcheck passed. Runtime image digest and settings matched. Control Ping remained 15 seconds. Zero restarts and no OOM at readback. The namespace owner and all 49 protected containers were unchanged. Fresh preview showed ready, no activation required, no configuration or environment drift. Temporary private renderer input was checksum-verified and removed after use.
- No paid inference or public/Tailnet end-to-end probe ran. Readiness does not establish heartbeat delivery, historical disconnect attribution or a change in production error rates.

Rollback requires a fresh [guarded rollback preview and approval](../ansible-operations.md#guarded-component-rollout) for `ai-sse-keepalive-proxy`. Use this transaction's owned snapshot, not a public template. Verify the prior `09fb8de` image (`sha256:6d3daaf1c23f15595b83c5c67c59985ced207bbfb6f8a49b65a741f47b0949fa`), absence of the application flag, unchanged 15-second Ping, health, namespace and adjacent identities. Stop on independent drift.
