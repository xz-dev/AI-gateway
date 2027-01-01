# Foreground Responses handshake (v1)

This is an opt-in gateway extension. It is not a guarantee of standard OpenAI foreground storage. Do not enable it based on a catalog check, a response ID, or a successful WS upgrade alone.

## Negotiation

1. On a trusted origin only, offer `X-Responses-Retention: v1` with a foreground streaming POST or a dedicated WS upgrade. Send no operation secret on an initial create. Never offer it for `store:false`, background, strict WS or an unrelated provider.
2. Keeper reserves capacity for the authenticated principal. It returns `X-Responses-Retention: v1; grace=300` and a fresh opaque `X-Responses-Operation` proof (32 random bytes encoded as 43 unpadded base64url characters) on the final HTTP 200 or WS 101. A WS offer covers a single create. Validate that create before activating the reservation. A rejection, disabled capability, incompatible request, absent or duplicated fields, or malformed proof cannot confer recovery. The response body and WS event schema do not change.
3. Associate the proof only with that principal, endpoint, operation and original response. Recovery requires a valid response ID and contiguous sequence. A 101 alone is not evidence that the model ran. A proxy that already committed an early HTTP 200 cannot add a late acknowledgement. Treat this as unconfirmed, never as proof that a replacement create is safe.
4. Require normal authentication and the operation proof on same-origin `GET /v1/responses/{id}?stream=true[&starting_after=N]` and `POST /v1/responses/{id}/cancel`. Do not follow redirects. Keep the proof out of URLs, logs, persistent checkpoints, diagnostics, provider traffic and usage events. Consume reserved fields at Keeper, including for native pass-through and rejection paths. Upstream fields must not forge confirmation.

Return a successful cancel as HTTP 200 with cancelled status. Reject stale readers and bound capacity. An authenticated, proven expired operation can return HTTP 410 with `response_retention_expired` only while expiry is verifiable. After state loss use an indistinguishable unavailable response (404), not a guessed expiry. Keep authentication failures distinct from expiry. Neither 404 nor a transport failure authorizes regeneration. A local 300-second expiry permits fresh execution only on the next eligible outer retry.

## Relay and diagnostics

The keepalive relay forwards end-to-end response fields, including repeats. It removes hop-by-hop fields and all fields named by `Connection`. Each WS leg negotiates its own accept value, subprotocol and compression. A 101 has no HTTP body. The front gateway owns business filtering. Do not send private signals in subprotocol names or Responses events.

`/provider-info` must distinguish configured transport, actual traffic, gateway acknowledgement and actual recovery outcome. A model catalog check is not a recovery probe. Label actual recovery traffic `SSE/recovery` or `WS/recovery` according to the wire transport, not the original transport. A WS-origin HTTP GET is `SSE/recovery`. V1 adds no WS attach operation.

## Capacity worksheet

`FOREGROUND_RETENTION` defaults to false. No deployment setting is changed. Admission counts reservations, live, detached and completed-but-reclaimable tasks until release. The following are ceilings, not promises that each task can reach its individual maximum simultaneously.

| Resource | Per task | Per authenticated principal | Process |
| --- | ---: | ---: | ---: |
| Tasks | 1 | 2 | 8 |
| Delivering readers | 1 | 2 | 8 |
| Journal including framing and index capacity | 8 MiB | 8 MiB | 16 MiB |

Use bounded chunks and charge allocated capacity, not only payload lengths. Limit fixed task metadata to 8 KiB per task, including identifiers and proof digest. Do not retain raw headers, request bodies or per-event object graphs. A reservation that cannot fit must not advertise support. Reuse Keeper's existing turn/socket slots, 1 MiB event ceiling and shared 16 MiB response work budget for transient buffers. Charge pinned chunks until the last reader releases them. Never evict the beginning of a live journal to admit another task.

At eight tasks the new journal and fixed state cost at most 16 MiB + 64 KiB. Against the compose 256 MiB Go soft limit, that leaves 239.9375 MiB for the rest of the heap, including the existing 16 MiB response work budget. The 384 MiB container limit leaves 128 MiB above the Go target for other charges, not another journal pool. This arithmetic is not an RSS guarantee. Require a saturated workload under the container limit before rollout. The existing history store and explicit background task spool are not foreground journals.

## Offline checks

- Build the relay and run `node ci/foreground-handshake.mjs <relay-binary> <plugin-node_modules>`. This exercises OpenAI SDK HTTP and WS upgrade headers against a synthetic endpoint with WS Ping enabled. Initial requests carry only the offer. The fixture checks an acknowledgement without proof, both valid response pairs and two same-origin GETs with their respective proofs. It rejects proof leakage to the URL or relay logs.
- In Keeper run `go test -race -run TestRetentionHeadersStayAtKeeper .` to check that reserved fields cannot escape to the provider or forge a reply on local POST, native POST, retrieval, cancel and WS rejection.
- These checks cover header carriage and isolation. They do not exercise a live retention reservation, authenticated attach or expiry.
