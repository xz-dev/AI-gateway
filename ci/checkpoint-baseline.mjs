// Historical control by default. Append --shared to test opt-in Keeper history on the same fixture.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { mock } from 'node:test';
import { setTimeout as delay } from 'node:timers/promises';
import { isDeepStrictEqual as equal } from 'node:util';

const [peer, binary, relay] = process.argv.slice(2, 5).map(p => resolve(p));
const shared = process.argv[5] === '--shared';
assert.equal(process.env.OPENAI_API_EXTENSION_CHECKPOINT_BASE_URL, undefined);
assert.ok(peer && binary && relay && process.env.PI_OFFLINE === '1');
assert.equal(process.env.OPENAI_API_EXTENSION_RETENTION_BASE_URL, undefined);
const { createOpenAIApiProvider } = await import(`${peer}/index.ts`);
const { closeResponsesWebSockets } = await import(`${peer}/src/responses-websocket-fetch.ts`);
const { checkpointCandidate } = await import(`${peer}/src/checkpoint-adapter.ts`);
const { decodeJsonBody, readJsonBody } = await import(`${peer}/tests/fixtures/wire-decode.ts`);
const { ResponsesWS } = await import(`${peer}/node_modules/openai/resources/responses/ws.mjs`);
const { WebSocketServer } = await import(`${peer}/node_modules/ws/wrapper.mjs`);
const { version } = JSON.parse(await readFile(`${peer}/node_modules/@earendil-works/pi-ai/package.json`, 'utf8'));
const host = '127.0.0.1';
const sent = [], received = [];
const wire = value => JSON.parse(JSON.stringify(value));
const size = input => Buffer.byteLength(JSON.stringify(input));
const original = ResponsesWS.prototype.send;
mock.method(ResponsesWS.prototype, 'send', function (event) {
  assert.equal(event.type, 'response.create');
  sent.push(wire(event));
  return original.call(this, event);
});
async function observePost(input, init) {
  const req = new Request(input, init);
  assert.equal(req.method, 'POST');
  assert.equal(new URL(req.url).hostname, host);
  sent.push(decodeJsonBody(Buffer.from(await req.clone().arrayBuffer()), req.headers.get('content-encoding')));
  const response = await fetch(req);
  assert.equal(response.status, 200, `POST ${req.headers.get('content-encoding') ?? 'identity'}`);
  return response;
}

const reasoning = { type: 'reasoning', id: 'rs_probe', summary: [], encrypted_content: 'opaque+/fixture==' };
const call = { type: 'function_call', id: 'fc_probe', call_id: 'call_probe', name: 'lookup',
  arguments: '{"query":"a\\nb"}', status: 'completed' };
let toolExecutions = 0;
const tools = [{ name: 'lookup', description: 'Synthetic only', parameters: { type: 'object',
  properties: { query: { type: 'string' } }, required: ['query'], additionalProperties: false } }];
// The SDK clones tool declarations. Keep the execution trap outside their enumerable wire data.
Object.defineProperty(tools[0], 'execute', { value() { toolExecutions++; throw new Error('unexpected tool execution'); } });
const text = 'result\n"ok" ✓';
const toolOutput = { type: 'function_call_output', call_id: call.call_id, output: text };
const user = content => ({ role: 'user', content, timestamp: 1 });
const encoded = text => ({ role: 'user', content: [{ type: 'input_text', text }] });
const reply = id => ({ type: 'message', role: 'assistant', id: `msg_${id}`, status: 'completed',
  content: [{ type: 'output_text', text: 'ok', annotations: [] }] });
let issueTool = false, upgrades = 0;
function respond(body, send) {
  received.push(body);
  const id = `resp_fixture_${String(received.length).padStart(2, '0')}`;
  const secondCall = issueTool && body.input.some(item => item.type === 'function_call');
  const output = !issueTool ? [reply(id)] : secondCall
    ? [{ ...reasoning, id: 'rs_second' }, { ...call, id: 'fc_second', call_id: 'call_second' }]
    : [reasoning, call];
  send({ type: 'response.created', response: { id, status: 'in_progress', output: [] } });
  output.forEach((item, output_index) => {
    const invoking = item.type === 'function_call';
    send({ type: 'response.output_item.added', output_index, item: invoking ? { ...item, arguments: '' } : item });
    if (invoking) send({ type: 'response.function_call_arguments.delta', output_index, delta: item.arguments });
    if (item.type === 'message') send({ type: 'response.output_text.delta', output_index, content_index: 0, delta: 'ok' });
    send({ type: 'response.output_item.done', output_index, item });
  });
  send({ type: 'response.completed', response: { id, status: 'completed', output,
    usage: { input_tokens: 1, output_tokens: 1, total_tokens: 2 } } });
}
const server = createServer(async (req, res) => {
  assert.equal(req.method, 'POST');
  assert.equal(req.url, '/v1/responses');
  const body = await readJsonBody(req);
  res.writeHead(200, { 'content-type': 'text/event-stream' });
  respond(body, event => res.write(`data: ${JSON.stringify(event)}\n\n`));
  res.end('data: [DONE]\n\n');
});
const ws = new WebSocketServer({ server });
ws.on('connection', socket => {
  upgrades++;
  socket.on('message', bytes => respond(JSON.parse(bytes), event => socket.send(JSON.stringify(event))));
});
server.listen(0, host);
await once(server, 'listening');
const dir = await mkdtemp('/var/tmp/keeper-baseline-');
const children = [];
async function start(executable, upstream, extra) {
  const child = spawn(executable, [], { env: { LISTEN_ADDR: `${host}:0`, UPSTREAM_URL: upstream,
    ...extra }, stdio: ['ignore', 'ignore', 'pipe'] });
  const closed = once(child, 'close');
  children.push({ child, closed });
  const ready = Promise.withResolvers();
  createInterface({ input: child.stderr }).on('line', line => {
    const match = line.match(/listening on 127\.0\.0\.1:(\d+)/);
    if (match) ready.resolve(`http://${host}:${match[1]}`);
  });
  const url = await Promise.race([ready.promise, closed.then(() => null), delay(5000, null, { ref: false })]);
  assert.ok(url, 'loopback service did not start');
  return url;
}
try {
  const keeper = await start(binary, `http://${host}:${server.address().port}`, { STORE_DIR: dir });
  // The relay decodes compressed requests before Keeper parses the JSON document.
  const baseUrl = `${await start(relay, keeper, { WS_PING_INTERVAL: '15s' })}/v1`;
  const model = { id: 'fixture', name: 'Fixture', provider: 'openai-api-extension', api: 'openai-responses',
    baseUrl, compat: { supportsResponseCheckpoints: true }, reasoning: true, input: ['text'],
    cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 }, contextWindow: 128000, maxTokens: 1024 };
  if (shared) process.env.OPENAI_API_EXTENSION_CHECKPOINT_BASE_URL = baseUrl;
  const { formatRecoveryDiagnostics } = await import(`${peer}/src/recovery-observability.ts`);
  const provider = createOpenAIApiProvider();
  for (const method of ['stream', 'streamSimple']) {
    const cached = 'websocket-cached';
    async function turn(label, messages, transport, parent, exclude = false, { store, warm = false, distance = 0, change = false } = {}) {
      if (!warm) closeResponsesWebSockets();
      const start = sent.length, before = upgrades;
      let full;
      const target = change === 'reencode' ? { ...model, id: 'fixture-next' } : model;
      const offered = change ? [{ ...tools[0], description: 'New settings' }] : tools;
      const output = await provider[method](target, { messages, tools: offered, systemPrompt: 'Fixture instructions' }, {
        transport, sessionId: `baseline-${method}`, apiKey: 'synthetic', maxRetries: 0, maxTokens: 512,
        signal: AbortSignal.timeout(5000), fetch: observePost, responseCheckpointExclude: exclude ? ['*'] : [],
        onPayload: payload => {
          if (store !== undefined) payload.store = store;
          if (change) Object.assign(payload, { model: 'fixture-next', reasoning: { effort: 'low' }, instructions: 'new', service_tier: 'auto' });
          full = wire(payload);
        },
      }).result();
      assert.equal(output.stopReason, issueTool ? 'toolUse' : 'stop', `${label}: terminal`);
      assert.equal(sent.length, start + 1, `${label}: client count`);
      assert.equal(received.length, start + 1, `${label}: upstream count`);
      assert.equal(upgrades - before, Number(transport === cached && !warm), `${label}: upgrade count`);
      const request = sent[start], upstream = received[start];
      assert.ok(request.previous_response_id === parent, `${label}: client parent`);
      assert.ok(!Object.hasOwn(upstream, 'previous_response_id'), `${label}: unexpanded reference`);
      const matched = parent ? messages.find(m => m.responseId === parent).responseCheckpoint.inputCount : 0;
      assert.ok(equal(request.input, full.input.slice(matched)) && request.input.length > 0, `${label}: transmitted input`);
      if (shared) {
        const mode = `${transport === cached ? 'WS' : 'SSE'}/${parent ? 'continuation' : 'full'}`;
        const info = formatRecoveryDiagnostics(baseUrl, `baseline-${method}`).find(line => line.startsWith('History:'));
        assert.ok(info?.includes(mode) && info.includes(`full=${size(full.input)} sent=${size(request.input)}`), `${label}: diagnostics`);
        if (parent) assert.ok(info.includes(`distance=${distance} `) && info.includes(`matched=${matched} `), `${label}: ancestor`);
        assert.ok(!info.includes('resp_') && !info.includes('synthetic') && !info.includes('opaque'), `${label}: private data`);
      }
      // Pi 0.84.2 omits completed status when it re-encodes a tool call. Keeper preserves the original.
      const exact = equal(upstream.input, full.input);
      if (!shared && parent && version === '0.84.2') {
        assert.ok(!exact && !Object.hasOwn(full.input[3], 'status'), `${label}: recheck legacy status drift`);
        assert.ok(equal(upstream.input, full.input.with(3, { ...full.input[3], status: 'completed' })),
          `${label}: drift beyond legacy tool status`);
      } else assert.ok(exact, `${label}: expanded input`);
      const { type, previous_response_id, input, ...settings } = request;
      const { type: upType, input: upInput, ...forwarded } = upstream;
      assert.ok(equal(settings, forwarded), `${label}: settings changed at Keeper`);
      const { input: fullInput, ...prepared } = full;
      assert.ok(equal(settings, prepared), `${label}: prepared settings`);
      assert.ok(settings.model === (change ? 'fixture-next' : model.id) && settings.tools[0].name === 'lookup', `${label}: model and tools`);
      assert.equal(settings.store, store ?? (!exclude && transport === cached));
      assert.equal(type, transport === cached ? 'response.create' : undefined);
      assert.equal(upType, type);
      if (transport === 'sse') assert.equal(settings.stream, true);
      console.log(method, label, JSON.stringify({ parent: !!parent, items: input.length, sent: size(input),
        full: size(fullInput), upstream: size(upInput), exact, store: settings.store }));
      return { output, full: full.input };
    }
    const first = user('start');
    if (shared) {
      for (const source of ['sse', cached]) {
        issueTool = false;
        const { output: seed } = await turn(`${source}-seed`, [first], source, undefined, false, { store: true });
        const parent = seed.responseCheckpoint?.version === 2 ? seed.responseId : undefined;
        if (source === 'sse' && version === '0.84.2') assert.equal(parent, undefined, 'recheck legacy SSE evidence');
        else assert.ok(parent, `${source}: missing stored checkpoint`);
        const next = [first, seed, user('next')];
        if (source === cached) {
          await turn('warm-ws', next, cached, parent, false, { warm: true });
          // 300 completed local turns; only the first and last have stored IDs.
          const branch = [first, seed];
          for (let i = 2; i < 300; i++) {
            const local = { ...seed, content: [{ type: 'text', text: `answer ${i}` }] };
            delete local.responseId;
            delete local.responseCheckpoint;
            branch.push(user(`turn ${i}`), local);
          }
          branch.push(user('turn 300'));
          const last = await turn('long-capture', branch, cached, parent, false, { distance: 298 });
          assert.ok(last.output.responseCheckpoint?.version === 2);
          branch.push(last.output, user('next'));
          const recent = await turn('long-recent', branch, 'sse', last.output.responseId);
          const missing = structuredClone(branch);
          delete missing.at(-2).responseId;
          const distant = await turn('long-distant', missing, 'sse', parent, false, { distance: 299 });
          delete missing[1].responseId;
          const miss = await turn('long-miss', missing, 'sse');
          assert.ok(equal(recent.full, distant.full) && equal(distant.full, miss.full), 'long branch changed');
        }
        for (const destination of ['sse', cached]) {
          const { output: b } = await turn(`${source} -> ${destination}`, next, destination, parent, false, { store: true });
          const latest = b.responseCheckpoint?.version === 2 ? b.responseId : parent;
          if (destination !== 'sse' || version !== '0.84.2') assert.equal(latest, b.responseId);
          const third = [...next, b, user('third')];
          await turn('chained', third, destination, latest, false, { distance: latest === parent ? 1 : 0 });
          const missing = structuredClone(third);
          delete missing.at(-2).responseId;
          const older = await turn('missing', missing, destination, parent, false, { distance: 1, store: false });
          assert.equal(older.output.responseCheckpoint, undefined);
          await turn('excluded', next, destination, undefined, true);
          const same = await turn('changed-settings', next, destination, parent, false, { change: true });
          const transformed = await turn('model-reencoded', next, destination, undefined, false, { change: 'reencode' });
          assert.notEqual(same.full[2].id, transformed.full[2].id, 'SDK no longer transforms the historical ID');
        }
      }
    }
    issueTool = true;
    const { output: a } = await turn('seed', [first], cached);
    issueTool = false;
    if (shared && version === '0.84.2') assert.equal(a.responseCheckpoint, undefined, 'legacy tool status mismatch');
    else assert.ok(a.responseCheckpoint && a.responseId, 'missing tool checkpoint');
    const tool = a.content.find(part => part.type === 'toolCall');
    assert.ok(tool.id === `${call.call_id}|${call.id}` && tool.arguments.query === 'a\nb');
    const history = [first, a, { role: 'toolResult', toolCallId: tool.id, toolName: call.name,
      content: [{ type: 'text', text }], isError: false, timestamp: 2 }];
    const control = await turn('full-ws', history, cached, undefined, true);
    const { status, ...legacyCall } = call;
    const instruction = { role: 'developer', content: 'Fixture instructions' };
    assert.ok(equal(control.full, [instruction, encoded(first.content), reasoning,
      version === '0.84.2' ? legacyCall : call, toolOutput]), 'encoded tool history');
    if (shared) {
      const parent = version === '0.84.2' ? undefined : a.responseId;
      for (const transport of ['sse', cached]) await turn('tool-result', history, transport, parent);
      issueTool = true;
      const second = await turn('second-tool', history, cached, parent, false, { store: false });
      issueTool = false;
      const followup = second.output.content.find(item => item.type === 'toolCall');
      assert.equal(followup.id, 'call_second|fc_second');
      assert.equal(second.output.responseCheckpoint, undefined);
      const complete = [...history, second.output, { ...history[2], toolCallId: followup.id }];
      const expanded = await turn('intervening-tool', complete, 'sse', parent, false, { distance: 1 });
      assert.deepEqual(expanded.full.filter(item => item.call_id).map(item => item.call_id),
        ['call_probe', 'call_probe', 'call_second', 'call_second']);
      assert.equal(toolExecutions, 0);
      continue;
    }
    const sse = await turn('intact-sse', history, 'sse');
    assert.ok(equal(sse.full, control.full) && !sse.output.responseCheckpoint, 'SSE gate');
    const { output: b, full } = await turn('intact-ws', history, cached, a.responseId);
    assert.ok(equal(full, control.full) && b.responseCheckpoint && b.responseId, 'WS positive control');
    const next = user('next');
    const intact = [...history, b, next];
    const latest = await turn('latest-ws', intact, cached, b.responseId);
    assert.ok(equal(latest.full, [...control.full, reply(b.responseId), encoded(next.content)]), 'latest history');
    const missing = structuredClone(intact);
    delete missing.at(-2).responseId;
    assert.ok(checkpointCandidate({ messages: history })?.responseId === a.responseId);
    assert.equal(checkpointCandidate({ messages: missing }), undefined);
    for (const transport of [cached, 'sse']) {
      const miss = await turn(`missing-${transport}`, missing, transport);
      assert.ok(equal(miss.full, latest.full), 'missing ID changed history');
    }
  }
  console.log('totals', JSON.stringify({ sent: sent.length, upstream: received.length, upgrades }));
} finally {
  mock.restoreAll();
  closeResponsesWebSockets();
  for (const { child } of children.reverse()) child.kill();
  for (const socket of ws.clients) socket.terminate();
  ws.close(); server.closeAllConnections(); server.close();
  await Promise.all(children.map(c => c.closed));
  await rm(dir, { recursive: true, force: true });
}
