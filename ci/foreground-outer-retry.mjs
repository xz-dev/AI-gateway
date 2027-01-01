// Real Pi retry scheduler and companion transport, one synthetic loopback origin. No upstream inference.
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { resolve } from 'node:path';

const [peer, retry] = process.argv.slice(2).map(p => resolve(p));
assert.ok(peer && retry && process.env.OPENAI_API_KEY === 'synthetic');
assert.equal(process.env.OPENAI_API_EXTENSION_RETENTION_BASE_URL, undefined);
const root = realpathSync(`${peer}/node_modules/@earendil-works`);
const { Type } = await import(`${root}/../typebox/build/index.mjs`);
const { createAgentSession, SessionManager, SettingsManager, DefaultResourceLoader } =
  await import(`${root}/pi-coding-agent/dist/index.js`);
const { getModel } = await import(`${root}/pi-ai/dist/compat.js`);
const { WebSocketServer } = await import(`${peer}/node_modules/ws/wrapper.mjs`);
const { createOpenAIApiProvider } = await import(`${peer}/index.ts`);
const { closeResponsesWebSockets } = await import(`${peer}/src/responses-websocket-fetch.ts`);
const host = '127.0.0.1';
const ownership = process.env.PROBE_OWNERSHIP === '1';
const sse = process.env.PROBE_SSE === '1';
assert.ok(!sse || ownership, 'PROBE_SSE requires PROBE_OWNERSHIP=1');

// Observe public boundaries separately from the SDK retry subscriber. Never log request data.
function observe(pi, trace) {
  const { seen } = trace;
  let failed;
  pi.on('input', () => { seen.inputs++; });
  pi.on('session_tree', () => { seen.trees++; });
  pi.on('agent_settled', event => { seen.settled++; if (event.aborted) seen.aborted++; });
  pi.on('tool_result', () => { seen.results++; });
  pi.on('turn_end', event => { if (event.outcome === 'error') failed = event.messageEntryId; });
  pi.on('context', (event, ctx) => {
    const leaf = ctx.sessionManager.getLeafEntry();
    const parent = leaf?.parentId && ctx.sessionManager.getEntry(leaf.parentId);
    trace.contexts.push({ ...seen, signal: ctx.signal, session: ctx.sessionManager.getSessionId(),
      leaf: leaf?.message?.role ?? leaf?.type, parent: parent?.message?.role ?? parent?.type,
      omitted: !!failed && leaf?.type === 'context_edit' && leaf.targetId === failed && leaf.replacement === null,
      activeResults: event.messages.filter(m => m.role === 'toolResult').length });
  });
}

async function exercise(mode) {
  const counts = { calls: 0, upgrades: 0, creates: 0, posts: 0, gets: 0, marked: 0, retries: 0, tools: 0, partial: 0, completed: 0 };
  const cwd = mkdtempSync(`${process.env.TMPDIR || '/var/tmp'}/outer-retry-`);
  const fault = mode === 'post-commit' ? 2 : 1;
  const cancel = ['cancel', 'manual', 'branch', 'continue'].includes(mode);
  const trace = { seen: { inputs: 0, trees: 0, settled: 0, aborted: 0, results: 0 }, contexts: [] };
  const bodies = [], effects = [], toolIds = [], ends = [], sdk = [];
  const emitted = new Map(), terminals = [];
  let deltas = 0;
  const server = createServer(async (req, res) => {
    if (req.method === 'GET') counts.gets++;
    else if (req.method === 'POST') {
      counts.posts++;
      if (sse) {
        assert.equal(req.url, '/v1/responses');
        const chunks = [];
        for await (const chunk of req) chunks.push(chunk);
        const raw = Buffer.concat(chunks);
        assert.ok(raw.length > 0); // Compare wire bytes, including any request compression.
        res.writeHead(200, { 'Content-Type': 'text/event-stream' });
        respond(raw, counts.posts, event => res.write(`event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`));
        return res.end(); // Clean EOF, missing response.completed on the faulting call.
      }
    } else assert.fail('unexpected HTTP method');
    res.writeHead(404).end();
  });
  const wss = new WebSocketServer({ server });
  wss.on('connection', ws => {
    counts.upgrades++;
    ws.on('message', raw => {
      assert.equal(JSON.parse(raw).type, 'response.create');
      counts.creates++;
      // Accept each create before breaking the transport, including the ambiguous pre-ID case.
      if (mode === 'before-id' && counts.calls === 1) return ws.terminate();
      const send = (event, cut = false) => ws.send(JSON.stringify(event), cut ? () => ws.terminate() : undefined);
      respond(raw, counts.creates, send);
    });
  });
  function respond(raw, generation, send) {
      if (ownership) assert.equal(generation, counts.calls, 'wire request outside its provider call');
      const id = `resp_fixture_${generation}`;
      send({ type: 'response.created', response: { id, status: 'in_progress', output: [] } });
      const output = [];
      if (ownership) bodies.push(raw);
      const withTool = ownership ? counts.calls <= fault + 1 || (mode === 'repeat-effect' && counts.calls === 3)
        : mode !== 'before-id' && counts.calls === 1;
      if (withTool) {
        if (ownership) {
          const message = { type: 'message', id: 'msg_fixture', role: 'assistant', content: [] };
          const part = { type: 'output_text', text: '', annotations: [] };
          send({ type: 'response.output_item.added', output_index: 0, item: message });
          send({ type: 'response.content_part.added', output_index: 0, content_index: 0, part });
          send({ type: 'response.output_text.delta', output_index: 0, content_index: 0, delta: 'shown' });
          output.push({ ...message, status: 'completed', content: [{ ...part, text: 'shown' }] });
          send({ type: 'response.output_item.done', output_index: 0, item: output[0] });
        }
        const index = output.length;
        const item = { type: 'function_call', id: 'fc_fixture', call_id: 'call_fixture', name: 'probe', arguments: '' };
        if (ownership) emitted.set(generation, `${item.call_id}|${item.id}`);
        send({ type: 'response.output_item.added', output_index: index, item });
        const complete = ownership || mode === 'complete-tool';
        send({ type: 'response.function_call_arguments.delta', output_index: index, item_id: item.id,
          delta: complete ? '{"value":1}' : '{"value":' }, !complete);
        if (!complete) return;
        output.push({ ...item, arguments: '{"value":1}', status: 'completed' });
        const cut = ownership && counts.calls === fault;
        send({ type: 'response.output_item.done', output_index: index, item: output[index] }, cut);
        if (cut) return;
      }
      counts.completed++;
      send({ type: 'response.completed', response: { id, status: 'completed', output,
        usage: { input_tokens: 1, output_tokens: 1, total_tokens: 2 } } });
  }
  server.listen(0, host);
  await once(server, 'listening');
  let session;
  try {
    const settingsManager = SettingsManager.inMemory({ retry: { enabled: true, maxRetries: 1, baseDelayMs: 80 } });
    const resourceLoader = new DefaultResourceLoader({ cwd, agentDir: cwd, settingsManager,
      extensionFactories: ownership ? [pi => observe(pi, trace)] : [],
      additionalExtensionPaths: mode === 'without-pi-retry' ? [] : [retry] });
    await resourceLoader.reload();
    const model = { ...getModel('openai', 'gpt-4o'), baseUrl: `http://${host}:${server.address().port}/v1` };
    const result = await createAgentSession({ cwd, agentDir: cwd, settingsManager, model, resourceLoader,
      sessionManager: SessionManager.inMemory(cwd), tools: ['probe'], customTools: [{ name: 'probe', label: 'probe', description: 'counter',
        parameters: Type.Object({ value: Type.Number() }), execute: async (id, args) => {
          if (ownership) {
            assert.equal(args.value, 1);
            toolIds.push(id);
            effects.push(counts.calls);
          }
          counts.tools++;
          return { content: [{ type: 'text', text: 'fixture' }], details: {} };
        } }] });
    session = result.session;
    assert.equal(result.extensionsResult.errors.length, 0);
    await session.bindExtensions({});
    assert.ok(session.getActiveToolNames().includes('probe'));
    const provider = createOpenAIApiProvider();
    const prepare = session.modelRuntime.prepareRequest.bind(session.modelRuntime);
    session.modelRuntime.prepareRequest = async (...args) => {
      const request = await prepare(...args);
      return { ...request, provider: { ...request.provider, streamSimple(m, context, options) {
        counts.calls++;
        assert.ok(counts.calls <= (ownership ? 4 : 3), 'unexpected additional provider call');
        if (ownership) {
          assert.equal(trace.contexts.length, counts.calls);
          const current = trace.contexts.at(-1);
          assert.ok(current.signal && current.signal === options.signal);
          assert.ok(current.session && current.session === options.sessionId && current.session === trace.contexts[0].session);
          current.keys = Object.keys(options).sort();
        }
        return provider.streamSimple({ ...m, api: 'openai-responses', provider: provider.id, baseUrl: model.baseUrl },
          context, { ...options, transport: sse ? 'sse' : 'websocket', maxRetries: 0, apiKey: 'synthetic' });
      } } };
    };
    session.subscribe(event => {
      if (ownership && event.type === 'auto_retry_end') sdk.push(['end', counts.calls, event.success]);
      if (event.type === 'auto_retry_start') {
        counts.retries++;
        if (ownership) sdk.push(['start', counts.calls]);
        if (cancel) setImmediate(() => session.abortRetry());
      }
      if (ownership && event.type === 'message_update' && event.assistantMessageEvent.type === 'text_delta') {
        assert.equal(event.assistantMessageEvent.delta, 'shown');
        deltas++;
      }
      if (event.type === 'message_end' && event.message.role === 'assistant') {
        const marked = !!event.message.errorMessage?.includes('[pi-retry]');
        const partial = !!event.message.errorMessage?.includes('Automatic replay stopped');
        if (ownership) {
          const { stopReason, content, usage } = event.message;
          ends.push([stopReason, content.map(x => x.type), usage.totalTokens]);
          terminals.push({ call: counts.calls, marked, partial, input: usage.input, output: usage.output,
            tools: content.filter(x => x.type === 'toolCall').map(x => x.id) });
        }
        if (marked) counts.marked++;
        if (partial) {
          assert.ok(event.message.content.some(block => block.type === 'toolCall'));
          counts.partial++;
        }
      }
    });
    await session.prompt('fixture');
    if (ownership) {
      const fresh = mode === 'branch' || mode === 'manual';
      if (mode === 'branch') {
        const user = session.sessionManager.getEntries().find(e => e.message?.role === 'user');
        await session.navigateTree(user.id);
      }
      if (fresh) await session.prompt('fixture');
      if (mode === 'continue') await session.agent.continue();
      const stopped = mode === 'without-pi-retry' || mode === 'cancel';
      const expectedEffects = stopped ? [] : mode === 'post-commit' ? [1, 3] : mode === 'repeat-effect' ? [2, 3] : [2];
      const calls = stopped ? 1 : expectedEffects.length + 2;
      assert.equal(counts.calls, calls);
      assert.equal(counts.creates, sse ? 0 : calls);
      assert.equal(counts.upgrades, sse ? 0 : calls);
      assert.equal(counts.posts, sse ? calls : 0);
      assert.equal(counts.gets, 0);
      assert.equal(counts.completed, calls - 1);
      assert.equal(counts.partial, 1);
      assert.equal(counts.marked, Number(mode !== 'without-pi-retry'));
      assert.equal(counts.retries, counts.marked);
      assert.deepEqual(sdk, counts.retries ? [['start', fault], ['end', cancel ? fault : fault + 1, !cancel]] : []);
      assert.equal(deltas, expectedEffects.length + 1);
      assert.equal(ends.length, calls);
      assert.deepEqual(ends[fault - 1], ['error', ['text', 'toolCall'], 0]);
      assert.deepEqual(effects, expectedEffects);
      for (const [i, terminal] of terminals.entries()) {
        const call = i + 1, failed = call === fault;
        assert.equal(terminal.call, call);
        assert.equal(terminal.marked, failed && mode !== 'without-pi-retry');
        assert.equal(terminal.partial, failed);
        assert.equal(terminal.input, failed ? 0 : 1);
        assert.equal(terminal.output, failed ? 0 : 1);
        assert.equal(ends[i][2], failed ? 0 : 2);
        assert.equal(terminal.tools.length, Number(failed || expectedEffects.includes(call)));
        if (terminal.tools.length) assert.ok(terminal.tools[0] && terminal.tools[0] === emitted.get(call));
      }
      assert.equal(toolIds.length, effects.length);
      for (const [i, id] of toolIds.entries()) assert.ok(id && id === emitted.get(effects[i]));
      assert.equal(counts.tools, effects.length);
      assert.equal(new Set(toolIds).size, stopped ? 0 : 1);
      const { toolCalls, toolResults, tokens } = session.getSessionStats();
      assert.equal(toolResults, effects.length);
      assert.equal(toolCalls, effects.length + 1);
      assert.equal(tokens.total, 2 * (calls - 1));
      assert.equal(trace.seen.aborted, 0);
      assert.equal(trace.seen.settled, fresh ? 2 : 1);
      assert.equal(trace.seen.results, effects.length);
      const sameWire = stopped ? null : bodies[fault - 1].equals(bodies[fault]);
      if (!stopped) {
        const before = trace.contexts[fault];
        assert.equal(sameWire, mode !== 'manual');
        assert.equal(before.settled, Number(cancel));
        assert.equal(before.inputs, fresh ? 2 : 1);
        assert.equal(before.trees, Number(mode === 'branch'));
        assert.equal(before.omitted, !fresh);
        assert.equal(before.leaf, fresh ? 'user' : 'context_edit');
        assert.equal(before.parent, fresh ? (mode === 'manual' ? 'context_edit' : 'system') : 'assistant');
        assert.equal(before.activeResults, Number(mode === 'post-commit'));
        assert.equal(before.results, before.activeResults);
        assert.ok(before.signal !== trace.contexts[fault - 1].signal);
        assert.ok(before.signal === trace.contexts[fault + 1].signal);
        assert.deepEqual(before.keys, trace.contexts[fault - 1].keys);
      }
      console.log(mode, JSON.stringify({ ...counts, sameWire, effects, deltas, toolCalls, toolResults, tokens: tokens.total }));
      return;
    }
    console.log(mode, JSON.stringify(counts));
    assert.equal(counts.posts + counts.gets, 0);
    assert.equal(counts.tools, Number(mode === 'complete-tool'));
    const stopped = mode === 'cancel' || mode === 'without-pi-retry';
    assert.equal(counts.retries, Number(mode !== 'complete-tool' && mode !== 'without-pi-retry'));
    assert.equal(counts.marked, Number(mode === 'partial-tool' || mode === 'cancel'));
    assert.equal(counts.partial, Number(mode !== 'complete-tool' && mode !== 'before-id'));
    assert.equal(counts.calls, stopped ? 1 : 2);
    assert.equal(counts.creates, mode === 'before-id' ? 5 : counts.calls);
    assert.equal(counts.upgrades, counts.creates);
    assert.equal(counts.completed, stopped ? 0 : mode === 'complete-tool' ? 2 : 1);
  } finally {
    await session?.dispose();
    closeResponsesWebSockets();
    for (const ws of wss.clients) ws.terminate();
    wss.close();
    server.closeAllConnections();
    server.close();
    rmSync(cwd, { recursive: true, force: true });
  }
}
const modes = ownership
  ? ['without-pi-retry', 'cancel', 'retry', 'manual', 'branch', 'continue', 'repeat-effect', 'post-commit']
  : ['without-pi-retry', 'partial-tool', 'cancel', 'complete-tool', 'before-id'];
for (const mode of modes) await exercise(mode);
