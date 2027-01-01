"""Wire assertions for test-catalog-routes.sh's isolated front and synthetic upstreams."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import http.client
import json
from pathlib import Path
import time


PATH = "/v1/models?client_version=fixture"
ROOT = "/models?client_version=fixture"


def get(encoding="identity", *, port=9080, path=PATH, group="ordinary", status=200, **headers):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        conn.request("GET", path, headers={"Authorization": f"Bearer {group}", "Accept-Encoding": encoding, **headers})
        res = conn.getresponse()
        data = res.read()
        assert res.status == status, (port, status, res.status)
        if port == 9080 and path in (PATH, ROOT) and status != 404:
            assert res.getheader("Cache-Control") == "private, no-cache"
            vary = [s.strip().lower() for s in res.getheader("Vary", "").split(",")]
            assert sorted(vary) == ["accept-encoding", "authorization", "x-variant"], vary
            assert res.getheader("ETag")
        if status != 200:
            assert not data
        return res.headers, data
    finally:
        conn.close()


def counters():
    return json.loads(get(port=8090, path="/__hits")[1])


plain, body = get("gzip", path="/v1/models")
assert not plain.get("Content-Encoding")
assert [row["id"] for row in json.loads(body)["data"]] == ["x", "z/a"]
for path in ("/models", "/models?client_version="):
    headers, data = get("gzip, br", path=path)
    assert not headers.get("Content-Encoding") and data == body
before = counters()
root, data = get(path=ROOT)
assert data == body and root["ETag"].startswith('"')
zipped, compressed = get("gzip", path=ROOT, Via="1.1 fixture")
assert zipped.get_all("Content-Encoding") == ["gzip"] and gzip.decompress(compressed) == data
assert zipped["ETag"] == "W/" + root["ETag"]
assert get("gzip", path=ROOT, status=304, **{"If-None-Match": root["ETag"]})[0]["ETag"] == zipped["ETag"]
get("gzip", path=ROOT, status=412, **{"If-Match": root["ETag"]})
assert get("gzip;q=0", path=ROOT)[1] == data
get("gzip", path=ROOT, group="revoked", status=404, **{"If-None-Match": root["ETag"]})
assert counters()["source"] == before["source"]
print("PASS versioned /models: Sub2API only, gzip/Via, validators, denial, plain controls")
start = counters()
identity, original = get()
tag = identity["ETag"]
assert not identity.get("Content-Encoding") and tag.startswith('"')
assert [row["slug"] for row in json.loads(original)["models"]] == ["z/a", "x"]
with ThreadPoolExecutor(4) as pool:
    assert all(result[1] == original for result in pool.map(lambda _: get(), range(4)))
after = counters()
assert after["sub2api"] - start["sub2api"] == after["source"] - start["source"] == 5
assert after["source_304"] - start["source_304"] == 4
for via in ({}, {"Via": "1.1 fixture"}):
    zipped, compressed = get("gzip", **via)
    assert zipped.get_all("Content-Encoding") == ["gzip"]
    assert gzip.decompress(compressed) == original and zipped["ETag"] == "W/" + tag
    assert get("gzip", status=304, **via, **{"If-None-Match": tag})[0]["ETag"] == zipped["ETag"]
for path, label, decoded, strong in [(ROOT, "root", body, root["ETag"]), (PATH, "v1", original, tag)]:
    before = counters()
    for encoding in ("br", "gzip, deflate, br", "BR; q=1, gzip;q=0.5"):
        headers, encoded = get(encoding, path=path, Via="1.1 fixture")
        assert headers.get_all("Content-Encoding") == ["br"], (path, encoding, headers)
        assert headers["ETag"] == "W/" + strong
        assert get(encoding, path=path, status=304, **{"If-None-Match": strong})[0]["ETag"] == headers["ETag"]
        get(encoding, path=path, status=412, **{"If-Match": strong})
    Path(f"/wire/{label}.json").write_bytes(decoded)
    Path(f"/wire/{label}.br").write_bytes(encoded)
    for encoding in ("br;q=0, gzip", "gzip, br;q=0.2", "br; q=0.000, gzip"):
        headers, encoded = get(encoding, path=path)
        assert headers.get_all("Content-Encoding") == ["gzip"] and gzip.decompress(encoded) == decoded
    get("br", path=path, group="revoked", status=404, **{"If-None-Match": strong})
    if path == ROOT:
        assert counters()["source"] == before["source"]
for encoding in ("gzip;q=0", "br;q=0.0", "br;q=0, *;q=1", "identity, gzip;q=0.5, br;q=0.5", "zstd"):
    headers, data = get(encoding)
    assert not headers.get("Content-Encoding") and data == original and headers["ETag"] == tag
for candidate in (tag, "W/" + tag):
    assert get(status=304, **{"If-None-Match": candidate})[0]["ETag"] == tag
    get("gzip", status=412, **{"If-Match": candidate, "If-None-Match": tag})
get(status=412, **{"If-Match": '"other"', "If-None-Match": tag})
get(status=412, **{"If-Match": "W/" + tag})
assert get(**{"If-Match": tag})[1] == original
assert [m["slug"] for m in json.loads(get(group="narrow", **{"If-None-Match": tag})[1])["models"]] == ["x"]
before = counters()
get(group="revoked", status=404, **{"If-None-Match": tag})
after = counters()
assert after["source"] == before["source"] and after["sub2api"] == before["sub2api"] + 1
print("PASS versioned front: concurrent readers, authorization, gzip/Via, identity, 200/304/412", len(original), len(compressed))

for port, path in [(9083, "/models-table/refresh"), (9080, "/v1/responses")]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        start = time.monotonic()
        conn.request("POST", path, b'{"stream":true}' if port == 9080 else b"", {"Accept-Encoding": "gzip, br"})
        res = conn.getresponse()
        assert res.status == 200 and not res.getheader("Content-Encoding")
        if port == 9083:
            assert json.loads(res.read())["upstream"] == "model-catalog"
        else:
            arrivals = [time.monotonic() - start for line in res if line.startswith(b"data: ")]
            assert len(arrivals) == 3 and arrivals[0] < 0.5 and arrivals[-1] - arrivals[0] > 1, arrivals
    finally:
        conn.close()
print("PASS uncompressed front diagnostics and incremental inference SSE")
