# Responses proxy and session-routing preflight — 2026-12-26 UTC

**Neither production component changed during this preflight.** Both changes subsequently shipped in the [2026-12-27 deployment](responses-routing-deployment-2026-12-27.md). Do not reuse a preview digest or stage directory from this run.

## Upload decoder and access logs

Proxy `main` advanced to `6124a150844435bca3a3be81de610cd456eab275`, including the verified-upload-EOF fix `d812346` and response-path redaction. [CI 51980856880](https://github.com/xz-dev/ai-sse-keepalive-proxy/actions/runs/51980856880) passed the test and image jobs. The published index is `sha256:352a1bd00a112fc59d1a23d438b70c73d824c746ee56248481b6118cfdca775d` (Linux amd64 and arm64). The isolated amd64 image matched the revision, non-root user and entrypoint. See [the pending-trailer refusal and post-EOF success](responses-local-acceptance-2026-12-27.md#integrated-follow-up). These were not production uploads.

The previous [deployed image](responses-keepalive-production-2026-12-25.md) was present, healthy, and matched its digest and revision. The baseline preview required no activation. The staged candidate replaced the pin in the private environment and Compose source. With the checksum-verified relative renderer input and Compose 2.40.3, all 50 rendered services matched except the selected image. The guarded component preview verified the registry manifest, no environment delta, a free writer lock, the namespace owner, 49 protected peers and recreation of the proxy alone. It made no changes. Control Ping remained 15 seconds and the Responses application heartbeat remained enabled.

At 17:28 UTC the listener namespace showed 15/15/18 established connections. A narrower pre-window check ending at 17:40 UTC counted only sockets owned by the proxy PID, ten seconds apart. Inbound and upstream counts were both 10/9/9, with zero queued bytes. These are not request counts. An idle queue does not exclude silent inference. Shutdown closes upgraded sockets before the HTTP drain. A safe interruption window was not established. No apply, production decoder test or post-activation readback occurred.

At 00:26:27, 00:26:37 and 00:26:47 UTC on 2026-12-27, a read-only check verified the same healthy `a008729` image, revision, process, start time and heartbeat settings. Proxy-owned established inbound and upstream sockets each measured **6/8/8**, with no other established sockets and zero queued bytes. The check reported `changed=0`, `unreachable=0`, `failed=0`. The samples still did not establish that recreation would spare active turns. No candidate was staged or applied in this check.

For a quiet or explicitly interruptible window, rebuild the private candidate from fresh live/controller checks. Repeat the [guarded deployment](../ansible-operations.md#guarded-component-rollout), including a fresh preview, traffic check and exact approval digest. Check runtime image, health, settings, unchanged neighbors, controller pins and a zero-drift preview. If rollback is necessary, use the transaction snapshot with its own fresh preview and approval. Do not recreate the namespace owner.

## Session-affine capacity

Only `gpt-6.3-astra` and `gpt-6.2-sol` change in the private candidate. Each keeps its first target and adds `eries/<alias>` at the same effective priority and weight. The route hashes `session_id`, then the caller key. It permits zero retries and zero fallback attempts. The candidate remained byte-identical after preview. This is a selection per request, not fan-out or guaranteed equal traffic.

### Isolated behavior

A network-disabled test used the front APISIX Responses routes, the published proxy, Keeper `556e4ab`, bridge `a00876a`, Sub2API `5c5204faf1`'s session resolver and normal Responses request builder, inner APISIX, and AISIX `e26168b32a`. Both APISIX planes and AISIX used the controller's pinned images. Listener addresses and diagnostic ports were localized. The test used synthetic credentials, two isolated copies of the candidate routing groups, synthetic target names and a recording origin instead of CPA. Sub2API used a fixed opted-in test account, **not** the production scheduler or a database. No live inference ran.

| Alias | First sessions: primary / eries | Subsequent requests on the same target |
| --- | ---: | ---: |
| `gpt-6.3-astra` | 15 / 17 | 56 / 56 |
| `gpt-6.2-sol` | 18 / 14 | 56 / 56 |

For each alias, 32 SSE sessions with one caller key and distinct `session-id` values were repeated over WS. Six were also repeated on each transport with `session_id` and with only `prompt_cache_key`. The explicit-header cases supplied a conflicting constant cache key. The origin saw the expected normalized identity and only the synthetic pool credential. Each of 176 client requests yielded one origin request. Repeating the experiment without the front yielded the same splits. The pinned Sub2API affinity tests passed 22 cases; CPA `6c19ca641c` passed three header extraction and precedence tests.

### Live evidence and limits

- The supported admin API showed all eight CPA-backed OpenAI API-key accounts enabled the affinity mapping. All eight used WS mode off with passthrough disabled. For each alias, one active schedulable exact or unrestricted mapping was confirmed and one mapping was unclassified. This is not proof of account selection, group coverage or credential availability. No account changed.
- The live CPA routing file declared fill-first, session affinity enabled and a one-hour TTL. Three additional fields explain why strict object equality with the example failed. Do not drop them. CPA credential selection is a separate decision from AISIX target selection. No live credential stickiness or capacity claim follows from the synthetic test.
- Running image identities for Sub2API, inner APISIX, AISIX and CPA matched their pins. The on-host AISIX resources matched the unchanged controller baseline. The inner route file inside APISIX matched the tested template. The front's two `/v1/responses` route definitions and global rules matched. Front and inner Nginx configuration differed from the templates. File comparisons do not prove live header propagation or effective in-memory routes.
- Native inventory listed all four requested targets. Baseline and candidate each had one missing **unrelated** secondary target. The guarded AISIX configuration preview stopped there (`changed=0`). The whole-file affinity checker also rejected the same existing single-target hash group on both inputs. Do not relax either check or change unrelated aliases to deploy this candidate. Restore the missing registration or separately review that route, and resolve the existing single-target group first. Then repeat the full checks, verify actual eligibility and schedule a guarded AISIX recreation and effective routing readback. A file copy alone does not activate these routes.
