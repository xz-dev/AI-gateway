# Catalog content negotiation — 2026-12-26

The versioned model-list handler returns identity JSON. It does not encode the body and does not implement Brotli or Zstandard. Gzip remains the existing front APISIX filter recorded on 2026-12-21; this change does not add a codec or a second compressor.

`Vary` on that response now includes `Authorization` and `Accept-Encoding`, so an outer gzip filter can keep identity and gzip apart. The handler ETag is still the strong hash of the identity bytes. `If-Match` uses a strong comparison and is evaluated before `If-None-Match`. A weak `If-None-Match` can return an empty 304. `gzip;q=0` does not change this handler's bytes because it never compresses them.
