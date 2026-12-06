const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

function service({ platform = 'ios', host = '192.0.2.5:8081', url, fetchImpl = fetch, timers = setTimeout } = {}) {
  const exports = {};
  const imports = {
    'expo-constants': { default: { expoConfig: { hostUri: host } } },
    'react-native': { Platform: { OS: platform } },
  };
  const code = ts.transpileModule(fs.readFileSync(path.join(__dirname, '../src/services/assistente.ts'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, esModuleInterop: false, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  vm.runInNewContext(code, {
    exports, require: name => imports[name], URL, AbortController,
    setTimeout: timers, clearTimeout, fetch: fetchImpl,
    process: { env: { EXPO_PUBLIC_AI_AGENT_URL: url } },
  });
  return exports;
}

const id = 'a'.repeat(43);
const response = { conversation_id: id, answer: 'Use Continuar sem conta.', sources: [], status: 'answered' };

test('assistente usa serviço independente no iOS/Android e URL explícita', () => {
  for (const platform of ['ios', 'android']) assert.equal(service({ platform }).ASSISTENTE_URL, 'http://192.0.2.5:8000');
  assert.equal(service({ url: 'https://assistente.test/' }).ASSISTENTE_URL, 'https://assistente.test');
});

test('envia só pergunta/contexto anônimo, sem cookies ou dados da agenda', async () => {
  let seen;
  const api = service({ fetchImpl: async (url, options) => { seen = { url, options }; return Response.json(response); } });
  assert.equal((await api.perguntarAssistente(' Como usar? ', id)).answer, response.answer);
  assert.deepEqual(JSON.parse(seen.options.body), { message: 'Como usar?', conversation_id: id });
  assert.equal(seen.options.credentials, 'omit');
  assert.deepEqual(Object.keys(seen.options.headers), ['Content-Type']);
  assert.equal(seen.url, 'http://192.0.2.5:8000/chat');
  await api.encerrarConversa(id);
  assert.equal(seen.url, 'http://192.0.2.5:8000/conversations/forget');
});

for (const [status, message] of [[410, /expirou/], [429, /minuto/], [503, /indisponível/], [422, /caracteres/]]) {
  test('erro HTTP ' + status + ' é apresentado sem conteúdo interno', async () => {
    const api = service({ fetchImpl: async () => new Response('segredo-interno', { status }) });
    await assert.rejects(api.perguntarAssistente('Teste'), error => error.status === status && message.test(error.message) && !error.message.includes('segredo'));
  });
}

test('offline e resposta inválida são tratados', async () => {
  const offline = service({ fetchImpl: async () => { throw new Error('network down'); } });
  await assert.rejects(offline.perguntarAssistente('Teste'), /Confira sua internet/);
  const invalid = service({ fetchImpl: async () => Response.json({ answer: 'sem contrato' }) });
  await assert.rejects(invalid.perguntarAssistente('Teste'), /resposta inválida/);
  await assert.rejects(invalid.perguntarAssistente(' '), /caracteres/);
});

test('tempo limite e cancelamento interrompem a requisição', async () => {
  const hangingFetch = (_url, { signal }) => new Promise((_resolve, reject) => {
    if (signal.aborted) reject(new Error('cancelado'));
    signal.addEventListener('abort', () => reject(new Error('cancelado')), { once: true });
  });
  const api = service({ fetchImpl: hangingFetch, timers: fn => setTimeout(fn, 5) });
  await assert.rejects(api.perguntarAssistente('Teste'), /demorou/);
  const controller = new AbortController();
  const pending = service({ fetchImpl: hangingFetch }).perguntarAssistente('Teste', undefined, controller.signal);
  controller.abort();
  await assert.rejects(pending, /cancelado/);
});

test('cliente mobile conversa por HTTP real com o serviço FastAPI', { skip: !process.env.SYNCMED_TEST_AGENT_URL }, async () => {
  const api = service({ url: process.env.SYNCMED_TEST_AGENT_URL });
  const first = await api.perguntarAssistente('Preciso criar conta?');
  assert.equal(first.status, 'answered');
  assert.match(first.answer, /Continuar sem conta/);
  const second = await api.perguntarAssistente('E sem internet?', first.conversation_id);
  assert.equal(second.conversation_id, first.conversation_id);
  await api.encerrarConversa(first.conversation_id);
  await assert.rejects(api.perguntarAssistente('Oi', first.conversation_id), error => error.status === 410);
});
