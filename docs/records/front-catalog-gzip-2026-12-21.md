# Front APISIX versioned catalog compression — 2026-12-21 UTC

At 06:18 UTC the operator applied the reviewed private configuration delta to the front APISIX 3.21.0 only. The versioned GET /v1/models route enables gzip level 6 for application/json, and varies 200/304/412 by Accept-Encoding as well as Authorization. The server snippet permits gzip for private responses through Via. No global gzip switch, inference changes, port changes or image changes. The root /models alias uses a different route. Public templates are not a copy of the deployment.

The controller check/diff showed two file changes. Three preflight established-connection counts were 1/1/1. The operator acquired the component lock, backed up both files, wrote the live bind mounts in place, tested and gracefully reloaded APISIX. All 50 Compose container identities and start times were unchanged. Health remained healthy; interruption duration was not measured. Final controller preview at 06:29 UTC showed no delta. The lock was released. No temporary account or API key was created.

## Verification and remaining risk

- Local identity returned 4,699,516 bytes and 500 models. Negotiated gzip returned 889,410 bytes, decoding to the same size and count. A conditional request returned 304 without a body. Isolated APISIX tests also compared decoded bytes and exercised the Via case.
- On the CDN path the origin access log showed about 889 KB sent and the client received 889,410 gzip bytes in 10.05 s (dynamic, not a cache hit). The Shanghai proxy path returned the same compressed length in 27.17 s and 11.56 s in two curl samples. These are HTTP payload sizes, not tunnel packet counts.
- A real inference before and after the reload succeeded. An isolated invocation of the released provider-info handler through the proxy succeeded in 14.04 s with 482 registered models, but six other attempts reached the 15 s deadline. One Node request with a longer deadline ended prematurely. Compression is verified; reliable completion within 15 s is **not**. The front's configured 10 s send timeout was not changed. Inspect delivery stalls separately before attributing them to a specific hop.

Rollback: under the deployment lock verify current file digests match the reviewed candidate. Restore both protected pre-change files from the catalog-gzip transaction under the deployment state directory in place, test, gracefully reload and repeat health, identity and application checks. A protected controller copy is retained. Do not replace the live server config with the repository template.
