import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

const calls: string[] = [];
let refusal: object | null = null;
let at = 9;
globalThis.fetch = (async (input: string, init?: { method?: string; body?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input} ${init?.body ?? ''}`.trim());
  const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  const chat = (bench_id: number | null) => ({ id: 5, title: 'Shelf', bench_id, created_at: '', last_active_at: '' });
  if (input === '/api/chats/5') return ok(chat(at));
  if (input.startsWith('/api/chats/5/conversations')) return ok({ talks: [], next: null });
  if (input === '/api/chats/5/file') return refusal ? ok(refusal, 409) : ((at = 2), ok(chat(2)));
  if (input === '/api/chats/5/project') return ok(chat(9));
  if (input === '/api/benches/9' || input === '/api/benches/2') return ok({ bench: { id: 9 }, pieces: [], shelf: [], recent: [], asks: [], undo_next: null, links: [] });
  if (input === '/api/benches') return ok({ benches: [] });
  if (input.startsWith('/api/chats?')) return ok({ chats: [], next: null });
  return ok({}, 404);
}) as unknown as typeof fetch;

const built = await build({
  stdin: { contents: "export * from './joining.ts'; export { summary, enterChat, leaveChat } from './openChat.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const filing = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./joining') & typeof import('./openChat');
const settled = () => new Promise((r) => setTimeout(r, 30));

test('moving a chat files it into the project picked and the chat then works on that project', async () => {
  filing.enterChat(5);
  await settled();
  assert.equal(await filing.moveTo(2), null);
  assert.ok(calls.includes('POST /api/chats/5/file {"project":2}'));
  assert.equal(filing.summary.value?.bench_id, 2);
});

test('a project with no room says so in plain words and the chat is left as it was', async () => {
  refusal = { code: 'refused', reason: 'full', detail: 'the project refused it' };
  filing.enterChat(5);
  await settled();
  const words = await filing.moveTo(2);
  assert.match(words ?? '', /no room.*Nothing moved/);
  assert.equal(filing.said({ code: 'in_project', reason: null, detail: '' } as never), 'This chat is already in a project.');
  refusal = null;
});

test('making a chat a project answers the project to open', async () => {
  assert.equal(await filing.becomeProject('Shelf'), 9);
  assert.ok(calls.includes('POST /api/chats/5/project {"title":"Shelf"}'));
});

after(() => filing.leaveChat());
