import assert from "node:assert/strict";
import { request, type IncomingHttpHeaders } from "node:http";
import { gunzipSync } from "node:zlib";
import { test } from "node:test";
import { startVersionedCatalogFixture } from "./versioned-catalog-fixture.ts";

const KEY = "fixture-key-9f3c";
const MODEL = "payload-model-9f3c";
const HIDDEN = "other-model-9f3c";

function read(url: string, headers: Record<string, string>): Promise<{ status: number; headers: IncomingHttpHeaders; body: Buffer }> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let status = 0;
    let responseHeaders: IncomingHttpHeaders = {};
    let started = false;
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      resolve({ status, headers: responseHeaders, body: Buffer.concat(chunks) });
    };
    const req = request(url, { headers }, (res) => {
      started = true;
      status = res.statusCode ?? 0;
      responseHeaders = res.headers;
      res.on("data", (chunk: Buffer) => chunks.push(chunk));
      res.on("end", finish);
      res.on("aborted", finish);
      res.on("error", finish);
    });
    req.on("error", (error) => {
      if (started) finish();
      else reject(error);
    });
    req.end();
  });
}

function fixture() {
  return startVersionedCatalogFixture({
    models: [{ id: MODEL }, { id: HIDDEN }],
    entitlements: { [KEY]: [MODEL] },
    etag: "catalog-v1",
  });
}

test("versioned catalog fixture filters, validates, compresses, truncates and counts without logging secrets", async () => {
  const open = await fixture();
  const url = `${open.url}/v1/models?client_version=1`;
  const auth = { Authorization: `Bearer ${KEY}` };

  const gzip = await read(url, { ...auth, "Accept-Encoding": "gzip" });
  assert.equal(gzip.status, 200);
  assert.equal(gzip.headers.etag, '"catalog-v1-gzip"');
  assert.deepEqual(JSON.parse(gunzipSync(gzip.body).toString()), { object: "list", data: [{ id: MODEL }] });
  assert.equal(open.stats.requests, 1);
  assert.equal(open.stats.bytes, gzip.body.length);

  const cached = await read(url, { ...auth, "Accept-Encoding": "gzip", "If-None-Match": '"catalog-v1-gzip"' });
  assert.equal(cached.status, 304);
  assert.equal(cached.body.length, 0);
  assert.equal(open.stats.bytes, gzip.body.length);

  const identity = await read(url, { ...auth, "Accept-Encoding": "gzip;q=0" });
  assert.equal(identity.status, 200);
  assert.equal(identity.headers.etag, '"catalog-v1"');
  assert.equal(identity.headers["content-encoding"], undefined);
  assert.deepEqual(JSON.parse(identity.body.toString()), { object: "list", data: [{ id: MODEL }] });

  const denied = await read(url, { Authorization: "Bearer someone-else" });
  assert.equal(denied.status, 401);
  assert.equal(denied.body.length, 0);
  await open.close();

  const slow = await startVersionedCatalogFixture({
    models: [{ id: MODEL }],
    entitlements: { [KEY]: [MODEL] },
    etag: "catalog-v1",
    headerDelayMs: 20,
    bodyDelayMs: 20,
  });
  const started = Date.now();
  await read(`${slow.url}/v1/models?client_version=1`, auth);
  assert.ok(Date.now() - started >= 40);
  await slow.close();

  const cut = await startVersionedCatalogFixture({
    models: [{ id: MODEL }],
    entitlements: { [KEY]: [MODEL] },
    etag: "catalog-v1",
    truncateAt: 4,
  });
  const partial = await read(`${cut.url}/v1/models?client_version=1`, auth);
  assert.equal(partial.body.length, 4);
  assert.ok(Number(partial.headers["content-length"]) > partial.body.length);
  assert.equal(cut.stats.bytes, 4);

  const text = `${open.log.text()}\n${slow.log.text()}\n${cut.log.text()}`;
  assert.equal(text.includes(KEY), false);
  assert.equal(text.includes(MODEL), false);
  assert.equal(text.includes(HIDDEN), false);
  await cut.close();
});
