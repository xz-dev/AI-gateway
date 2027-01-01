// Run with an isolated HOME and an installed Pi dependency tree. Never call a model.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { mkdtempSync, rmSync } from 'node:fs';

const [root, retry] = process.argv.slice(2).map(p => resolve(p));
assert.ok(process.env.OPENAI_API_KEY === 'synthetic', 'Use an isolated environment with a synthetic key');
assert.ok(root && retry, 'Pass the @earendil-works directory and pi-retry/index.ts');
const { createAgentSession, SessionManager, SettingsManager, DefaultResourceLoader } =
  await import(`${root}/pi-coding-agent/dist/index.js`);
const { generateBranchSummary } = await import(`${root}/pi-coding-agent/dist/core/compaction/branch-summarization.js`);
const { getModel } = await import(`${root}/pi-ai/dist/compat.js`);
const { AssistantMessageEventStream } = await import(`${root}/pi-ai/dist/utils/event-stream.js`);
const cwd = mkdtempSync('/var/tmp/pi-identity-');
const agentDir = cwd;
const settingsManager = SettingsManager.inMemory({ retry: { enabled: true, maxRetries: 1, baseDelayMs: 10 } });
const boundaries = [];
const events = [];
const bindings = [];
let pending;
let failedEntry;
const queued = process.env.PROBE_QUEUE === '1';
const resourceLoader = new DefaultResourceLoader({ cwd, agentDir, settingsManager,
  additionalExtensionPaths: [retry], extensionFactories: [pi => {
    for (const name of ['input', 'session_compact', 'session_tree', 'session_shutdown', 'tool_execution_start']) {
      pi.on(name, () => { pending = undefined; });
    }
    for (const name of ['context', 'agent_start', 'agent_end', 'agent_settled', 'turn_start', 'turn_end']) {
      pi.on(name, (event, ctx) => {
        if (name === 'turn_end' && event.outcome === 'error') failedEntry = event.messageEntryId;
        if (name === 'agent_settled') {
          if (failedEntry) {
            const leaf = ctx.sessionManager.getLeafEntry();
            events.push(['settledAfterOmission', leaf?.type === 'context_edit' && leaf.targetId === failedEntry && leaf.replacement === null]);
          }
          pending = undefined;
          failedEntry = undefined;
        }
        if (name === 'context') {
          const leaf = ctx.sessionManager.getLeafEntry();
          bindings.push({ signal: ctx.signal, messages: event.messages, queued: ctx.hasPendingMessages(),
            omitted: leaf?.type === 'context_edit' && leaf.targetId === failedEntry && leaf.replacement === null });
        }
        events.push([name, Object.keys(event).sort()]);
        if (name === 'turn_end') boundaries.push([event.outcome, event.continue]);
      });
    }
  }] });
await resourceLoader.reload();
globalThis.fetch = async () => { throw new Error('Network disabled in probe'); };
const model = { ...getModel('openai', 'gpt-4o'), baseUrl: 'http://127.0.0.1:1' };
const { session, extensionsResult } = await createAgentSession({ cwd, agentDir, settingsManager,
  model, resourceLoader, sessionManager: SessionManager.inMemory(cwd), tools: [] });
try {
  assert.deepEqual(extensionsResult.errors, []);
  await session.bindExtensions({});
  const calls = [], outcomes = [];
  session.subscribe(e => {
    if (e.type === 'auto_retry_start') outcomes.push(e.type);
    if (e.type === 'message_end' && e.message.role === 'assistant')
      outcomes.push(e.message.errorMessage?.includes('[pi-retry]') ? 'marked' : e.message.stopReason);
  });
  let phase = 'initial';
  let summary;
  const prepare = session.modelRuntime.prepareRequest.bind(session.modelRuntime);
  session.modelRuntime.prepareRequest = async (...args) => {
    const request = await prepare(...args);
    return { ...request, provider: { ...request.provider, streamSimple: synthetic } };
  };
  const summaries = new WeakSet();
  function synthetic(m, context, options) {
    const stream = new AssistantMessageEventStream();
    const summaryCall = summaries.has(options.signal);
    const binding = bindings.at(-1);
    // Compare the full synthetic provider input, not just the user text or history prefix.
    const request = JSON.stringify([m.baseUrl, m.provider, m.id, options.sessionId, options.reasoning, context]);
    const bound = !!binding?.signal && binding.signal === options.signal && !options.signal.aborted;
    const claim = bound && !binding.queued && binding.omitted && pending === request;
    if (bound) pending = undefined;
    calls.push({ phase: summaryCall ? 'summary' : phase, options, link: {
      claim, queued: binding?.queued,
      omitted: binding?.omitted,
      signal: !!binding?.signal && binding.signal === options.signal,
      messages: binding?.messages === context.messages,
      lastMessage: binding?.messages.at(-1) === context.messages.at(-1),
    } });
    const fail = phase === 'initial' || phase === 'cancel';
    if (fail && bound) pending = request;
    if (phase === 'initial') phase = 'retry';
    const message = { role: 'assistant', model: m.id, provider: m.provider, api: m.api,
      content: [{ type: 'text', text: 'fixture' }], timestamp: Date.now(),
      usage: { input: 0, output: 0, totalTokens: 0, cacheRead: 0, cacheWrite: 0,
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
      stopReason: fail ? 'error' : 'stop',
      ...(fail ? { errorMessage: 'Responses WS stream interrupted after partial output. Automatic replay stopped.' } : {}) };
    stream.push({ type: 'start', partial: message });
    stream.push(fail ? { type: 'error', reason: 'error', error: message } : { type: 'done', reason: 'stop', message });
    stream.end();
    return stream;
  }
  session.subscribe(e => {
    if (e.type !== 'auto_retry_start') return;
    if (phase === 'cancel') return setImmediate(() => session.abortRetry());
    if (queued) void session.followUp('same');
    const { signal } = new AbortController();
    summaries.add(signal);
    summary = generateBranchSummary(session.sessionManager.getBranch(), {
      model, signal, apiKey: 'synthetic', streamFn: session.agent.streamFunction,
    });
  });
  await session.prompt('same');
  await summary;
  phase = 'manual';
  await session.prompt('same');
  phase = 'cancel';
  await session.prompt('same');
  assert.equal(pending, undefined, 'Cancellation must clear the pending operation before any new input');
  phase = 'fork';
  const manager = session.sessionManager;
  manager.createBranchedSession(manager.getLeafId());
  session.agent.sessionId = manager.getSessionId();
  await session.prompt('same');
  console.log(JSON.stringify({ outcomes, boundaries, calls: calls.map(({ phase, options, link }) => ({ phase, link,
    keys: Object.keys(options).sort(), identityKeys: Object.keys(options.identity ?? {}),
    sameSession: options.sessionId === calls[0].options.sessionId,
    sameSignal: options.signal === calls[0].options.signal })), hooks: Object.fromEntries(events) }));
  if (queued) assert.ok(calls.some(c => c.phase === 'retry' && c.link.queued));
  assert.deepEqual(calls.filter(c => c.link.claim).map(c => c.phase), queued ? [] : ['retry']);
  assert.equal(pending, undefined);
  const extra = queued ? ['stop'] : [];
  assert.deepEqual(outcomes, ['marked', 'auto_retry_start', 'stop', ...extra, 'stop', 'marked', 'auto_retry_start', 'stop']);
  assert.deepEqual(calls.map(c => c.phase).sort(), ['cancel', 'fork', 'initial', 'manual', 'retry', ...(queued ? ['retry'] : []), 'summary']);
  const byPhase = Object.fromEntries(calls.map(c => [c.phase, c.options]));
  for (const name of ['retry', 'manual', 'cancel']) {
    assert.equal(byPhase[name].sessionId, byPhase.initial.sessionId);
    assert.notEqual(byPhase[name].signal, byPhase.initial.signal);
  }
  assert.notEqual(byPhase.summary.sessionId, byPhase.initial.sessionId);
  assert.notEqual(byPhase.fork.sessionId, byPhase.initial.sessionId);
  assert.deepEqual(Object.keys(byPhase.retry).sort(), Object.keys(byPhase.manual).sort());
} finally {
  await session.dispose();
  rmSync(cwd, { recursive: true, force: true });
}
