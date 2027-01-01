// Run inside the isolated namespace created by test-catalog-chain.sh.
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { setTimeout as delay } from 'node:timers/promises';
import { createHTTPServer } from '../services/routing/model-catalog/src/server.ts';
import { channels, harness } from '../services/routing/model-catalog/tests/catalog-harness.ts';

const root = 'http://127.0.0.1';
const path = '/v1/models?client_version=fixture';
const ids = ['codex/a', 'codex/b'];
if (process.argv[2] === 'serve') {
  const h = await harness({ after() {} }, {
    native: [...ids, 'codex/hidden'].map(slug => ({ slug, display_name: slug, context_window: 64000 })),
    channels: channels([{ prefix: 'codex', models: ['a', 'b', 'hidden'] }]),
    yaml: 'metadata:\n  chain: ["@self"]\n',
  });
  const counts = { checks: 0, full: 0, hits: 0, bytes: 0 };
  const server = createHTTPServer(h.service, h.log);
  server.on('request', (req, res) => {
    if (!req.url.startsWith('/v1/models?')) return;
    res.on('finish', () => {
      if (res.statusCode === 304) counts.hits++;
      if (res.statusCode === 200) counts.full++;
      counts.bytes += Number(res.getHeader('content-length') ?? 0);
    });
  });
  server.listen(8090, '127.0.0.1');
  let mode = 'ordinary';
  createServer((req, res) => {
    if (req.url === '/counts') return res.end(JSON.stringify(counts));
    if (req.method === 'POST' && ['/ordinary', '/narrow', '/revoked'].includes(req.url)) {
      mode = req.url.slice(1);
      return res.end();
    }
    counts.checks++;
    if (mode === 'revoked') return res.writeHead(401, { 'content-length': 0 }).end();
    const allowed = mode === 'narrow' ? ids.slice(1) : ids;
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ data: allowed.map(id => ({ id })) }));
  }).listen(8080, '127.0.0.1');
} else {
  async function ready(url) {
    for (let attempt = 0; attempt < 100; attempt++) {
      const res = await fetch(url, { signal: AbortSignal.timeout(1000) }).catch(() => null);
      await res?.body?.cancel();
      if (res?.ok) return;
      await delay(100);
    }
    throw new Error('fixture not ready');
  }
  await ready(`${root}:9081/healthz`);
  await ready(`${root}:9083/models-table`);
  if (process.argv[2] === 'ready') process.exit(0);
  let first;
  let sourceBytes;
  let etag;
  for (const [phase, status, full, hits] of [['cold', 200, 1, 0], ['repeat', 200, 1, 1], ['conditional', 304, 1, 2], ['narrow', 200, 2, 2]]) {
    if (phase === 'narrow') await fetch(`${root}:8080/narrow`, { method: 'POST' });
    const headers = { Authorization: 'Bearer fixture', 'Accept-Encoding': 'identity' };
    if (phase === 'conditional' || phase === 'narrow') headers['If-None-Match'] = etag;
    const res = await fetch(`${root}:9080${path}`, { headers, signal: AbortSignal.timeout(10000) });
    const body = await res.text();
    const counts = await (await fetch(`${root}:8080/counts`)).json();
    console.log(phase, res.status, Buffer.byteLength(body), counts);
    assert.equal(res.status, status);
    assert.deepEqual([counts.checks, counts.full, counts.hits], [full + hits, full, hits]);
    if (phase === 'cold') {
      first = body;
      sourceBytes = counts.bytes;
      assert.ok(sourceBytes > 0);
      etag = res.headers.get('etag');
      assert.ok(etag);
    }
    assert.equal(counts.bytes, sourceBytes * full);
    if (phase === 'repeat') assert.ok(body === first);
    if (status === 304) assert.equal(body.length, 0);
    else assert.ok(JSON.stringify(JSON.parse(body).models.map(m => m.slug)) === JSON.stringify(phase === 'narrow' ? ids.slice(1) : ids));
  }
}
