// node ci/foreground-handshake.mjs <relay executable> <plugin node_modules>
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { once } from 'node:events';
import http from 'node:http';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const require = createRequire(resolve(process.argv[3], 'probe.cjs'));
const { OpenAI } = require('openai');
const { ResponsesWS } = require('openai/resources/responses/ws');
const { WebSocketServer } = require('ws');
const host = '127.0.0.1';
const ack = 'v1; grace=300';
const proofs = new Map();
const headers = { 'X-Responses-Retention': 'v1' };
const received = [];
function issue(req, id) {
  received.push(req.headers['x-responses-operation'] === undefined &&
    req.headers['x-responses-retention'] === 'v1' && req.url === '/v1/responses');
  const proof = randomBytes(32).toString('base64url');
  proofs.set(id, proof);
  return proof;
}
const upstream = http.createServer((req, res) => {
  if (req.method === 'GET') {
    const url = new URL(req.url, 'http://localhost');
    const proof = proofs.get(url.pathname.split('/').at(-1));
    received.push(!!proof && req.headers['x-responses-operation'] === proof &&
      !req.url.includes(proof) && url.searchParams.get('starting_after') === '42');
  } else {
    const proof = issue(req, 'resp_http');
    res.setHeader('X-Responses-Retention', ack);
    if (req.headers['x-fixture'] !== 'ack-only') res.setHeader('X-Responses-Operation', proof);
  }
  res.writeHead(200, { 'Content-Type': 'text/event-stream' });
  res.end('data: [DONE]\n\n');
});
const server = new WebSocketServer({ server: upstream });
server.on('headers', (lines, req) => {
  lines.push(`X-Responses-Retention: ${ack}`, `X-Responses-Operation: ${issue(req, 'resp_ws')}`);
});
server.on('connection', socket => socket.close());
upstream.listen(0, host);
await once(upstream, 'listening');
const port = http.createServer().listen(0, host);
await once(port, 'listening');
const address = `${host}:${port.address().port}`;
await new Promise(done => port.close(done));
const relay = spawn(resolve(process.argv[2]), [], { env: {
  UPSTREAM_URL: `http://${host}:${upstream.address().port}`, LISTEN_ADDR: address, WS_PING_INTERVAL: '15s',
} });
const closed = once(relay, 'close');
let log = '';
for (const pipe of [relay.stdout, relay.stderr]) pipe.on('data', chunk => { log += chunk; });
try {
  for (let i = 0; i < 100; i++) {
    if (await fetch(`http://${address}/healthz`).then(r => r.ok, () => false)) break;
    assert.equal(relay.exitCode, null);
    await delay(10);
  }
  const client = new OpenAI({ baseURL: `http://${address}/v1`, apiKey: 'synthetic', maxRetries: 0, timeout: 3000 });
  const create = { model: 'fixture', input: 'fixture', stream: true };
  const negative = await client.responses.create(create, { headers: { ...headers, 'X-Fixture': 'ack-only' } }).asResponse();
  await negative.text();
  assert.equal(negative.headers.get('x-responses-retention'), ack);
  assert.ok(!negative.headers.has('x-responses-operation'));
  const response = await client.responses.create(create, { headers }).asResponse();
  await response.text();
  assert.equal(response.headers.get('x-responses-retention'), ack);
  const ws = new ResponsesWS(client, { headers, handshakeTimeout: 3000 });
  const socket = ws.socket.platformSocket;
  const [upgrade] = await once(socket, 'upgrade');
  assert.equal(upgrade.headers['x-responses-retention'], ack);
  socket.close();
  for (const [id, proof] of [['resp_http', response.headers.get('x-responses-operation')],
    ['resp_ws', upgrade.headers['x-responses-operation']]]) {
    assert.ok(proof && proof === proofs.get(id), 'Missing or changed operation proof');
    const replay = await client.responses.retrieve(id, { stream: true, starting_after: 42 }, {
      headers: { 'X-Responses-Operation': proof }, fetchOptions: { redirect: 'error' },
    }).asResponse();
    await replay.text();
  }
  assert.deepEqual(received, [true, true, true, true, true]);
} finally {
  relay.kill();
  server.close();
  upstream.close();
  await closed;
  for (const proof of proofs.values()) assert.ok(!log.includes(proof), 'Operation proof in relay output');
}
