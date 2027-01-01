# Proxy decoder and session-affine routes — 2026-12-27 UTC

**Both changes are live.** The operator authorized interruption, then approved the two existing route repairs and AISIX recreation. The changes ran serially. Socket counts below are samples ten seconds apart, not request counts. Neither the duration of interruption nor the number of interrupted turns was measured.

## Proxy

The [previous preflight](responses-routing-preflight-2026-12-26.md) did not activate anything. New live and controller checksums matched. A checksum-verified private renderer input and Compose 2.40.3 reproduced all 50 services with just the proxy image changed. One read-only preview lost its SSH connection at the image check. A fresh preview through the same guarded path passed. It verified the registry manifest, no environment changes, the existing rollback image, free writer lock, healthy namespace and 49 protected containers.

- Proxy-owned inbound and upstream connections each measured 7/7/8. Queued bytes were 603/0/0. The operation used the reviewed digest. `deploy.yml` ran 02:07:14–02:09:41. The proxy started at 02:08:53.
- The new revision is `6124a150844435bca3a3be81de610cd456eab275`, digest `sha256:352a1bd00a112fc59d1a23d438b70c73d824c746ee56248481b6118cfdca775d`. Control Ping stayed at 15 seconds and the Responses application heartbeat stayed on. The image, grouped snapshot permissions and hashes, success receipt, namespace and 49 unchanged peers were verified. The proxy was healthy with no restart or OOM at readback. Private controller pins matched the three deployed files. A fresh preview reported `changed=0`, no drift and no activation required.
- Inside the proxy namespace `/healthz` returned 200 and a truncated gzip upload returned 400. No inference was requested. The [503 before EOF and success after EOF](responses-local-acceptance-2026-12-27.md#integrated-follow-up) were verified in isolation, not by saturating production. Neither a 503-rate improvement nor the elimination of legitimate decoder contention is established.

## AISIX

The original preview refused a missing secondary on `glm-5.3-flash`. The whole-file affinity checker rejected the existing one-target hash on `grok-4.7`. The operator approved only these repairs in addition to the two requested routes:

| Alias | Verified effective change |
| --- | --- |
| `gpt-6.3-astra` | Keep the original target and add `eries/gpt-6.3-astra`. |
| `gpt-6.2-sol` | Keep the original target and add `eries/gpt-6.2-sol`. |
| `glm-5.3-flash` | Remove only the missing second membership. Retain the first and third in order, `max_fallbacks: 1`. |
| `grok-4.7` | Keep the only target, use `failover`, remove `hash_on`, zero retries and fallbacks. |

Both GPT routes use `consistent_hash` on `session_id`, then caller `api_key`, effective priority 0 and weight 1 for both targets, `retries: 0` and `max_fallbacks: 0`. Only those two routes gained eries. This selects one target, not simultaneous requests. The provider key and cooldown policy did not change.

All four direct GPT targets were present in native CPA inventory. The pinned AISIX binary validated the candidate offline. Whole-file affinity, resource policy, orphan and guarded configuration checks passed. The authenticated pre-change Admin list matched all 75 model values. The exact semantic delta was four changed routes and two added direct models. A fresh guard compared the free component lock, project identities, local image, three Compose sources, unmanaged configuration, resources and baseline before apply.

AISIX process-tree inbound counts were 8/7/7 and upstream counts were 7/4/4 with empty queues. `deploy-config.yml` ran 02:25:16–02:26:06. Only AISIX was recreated, at 02:25:55, with the same image and namespace owner. The managed predeploy copy matched the original. The optional command probe was unavailable (127). Independent authenticated `/admin/v1/models` and `/admin/v1/models/status` reads succeeded at 02:26:09. **All 77 IDs and complete model values matched**, including routing, target order and provider references. All four GPT targets reported healthy. All 49 other container identities and states matched. The controller adopted the verified resources. A fresh preview from the normal private source reported `changed=0`, no effective change and no unmanaged config drift.

The supported Sub2API admin API reported all eight CPA-backed OpenAI API-key accounts with affinity headers enabled, WS mode off and passthrough disabled. Each alias had one unchanged-name account with active and schedulable flags and a group, and one mapping to a different name. This does not prove real-time quota, a specific caller's group, credential selection or actual session distribution. The [176 one-origin checks and same-session repeats](responses-routing-preflight-2026-12-26.md#isolated-behavior) were synthetic. No account, group or moderation setting changed. No public probe, paid inference or real session collection ran.

### What would establish live distribution

No live traffic sample was collected. In AISIX `e26168b32a`, `crates/aisix-proxy/src/responses.rs` records the incoming logical `model` and the selected `upstream_model` separately. The latter uses the target's `model_name`, not its display name. `crates/aisix-obs/src/metrics.rs` includes both on `aisix_proxy_requests_total` and can also include caller identifiers. Do not export a raw scrape. CPA's usage queue is not a read-only substitute: `GetUsageQueue` pops records.

If an authorized monitoring system already retains these labels, request only aggregate increments by the two exact logical aliases and their verified target names. Select successful `/v1/responses` requests with `is_fallback=false`. Verify that each target name is unambiguous and that all instances used the same routing configuration. Compute increments per series before summing. Split the interval at restarts or resets. Exclude direct target calls and do not sum a second counter for the same requests.

Positive counts for both targets of an alias would show traffic on both paths during that interval. They would not prove a session split, persistent target or credential affinity, a caller's eligibility, one execution per request or improved throughput. Those require separate evidence. Health and the routing configuration alone establish none of those outcomes.

## Recovery constraints

The later AISIX recreation changed a protected identity in the proxy's rollback receipt. Do not assume the old proxy snapshot can be applied now. Reconcile the new neighbor state first. Use a fresh guarded plan and approval for any reversal; never bypass a snapshot refusal or recreate a namespace owner.

AISIX has no `rollback-config.yml` profile. Preserve the predeploy copy for evidence. The old file still has the missing native target. The repairs-only variant passes native policy and binary validation but has no hash group, so it fails the whole-file affinity requirement. Neither is a validated wholesale rollback. Each single-alias reversal retaining the other hash group passed local policy and affinity checks. Before using any reversal, review scope again and run a fresh registered-target and drift preview, then the supported AISIX deployment and authenticated readback. Never copy a file alone to activate routing.
