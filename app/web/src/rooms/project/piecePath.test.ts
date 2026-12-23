import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

const talks = (...ids: number[]) => ({ talks: [{ id: 1, turns: [{ id: 2, piece_ids: ids }] }], next: null });
globalThis.fetch = (async (input: string) => {
  const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
  if (input === '/api/benches/9') return ok({ pieces: [{ id: 20, version_of: null, changed_at: '2026-12-01T00:00:00Z' }, { id: 21, version_of: 20, changed_at: '2026-12-02T00:00:00Z' }], shelf: [{ id: 7 }] });
  if (input === '/api/saved?limit=50&bench_id=9') return ok({ saved: [{ piece_id: 5, newest_id: 8 }] });
  if (input === '/api/chats?limit=50&project=9') return ok({ chats: [{ id: 3 }, { id: 4 }] });
  if (input.startsWith('/api/chats/3/conversations')) return ok(talks(11));
  if (input.startsWith('/api/chats/4/conversations')) return ok(talks(5, 12));
  return new Response('{}', { status: 500 });
}) as unknown as typeof fetch;

const built = await build({
  stdin: { contents: "export * from './piecePath.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { piecePath } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./piecePath');

test('an archived piece, or a save\'s newest version, opens at its row on the project\'s page', async () => {
  assert.equal(await piecePath(9, 7), '/project/9#piece-7');
  assert.equal(await piecePath(9, 8), '/project/9#piece-8');
});

test('a piece the project\'s page does not draw opens in the chat that draws it', async () => {
  assert.equal(await piecePath(9, 12), '/chat/4#piece-12');
  assert.equal(await piecePath(9, 5), '/chat/4#piece-5');
});

test('a piece no chat draws opens at its tile on the project, an older version of one at the page', async () => {
  assert.equal(await piecePath(9, 21), '/project/9#piece-21');
  assert.equal(await piecePath(9, 20), '/project/9');
});

test('a piece the project does not hold, or a bench that does not read, opens the project', async () => {
  assert.equal(await piecePath(9, 99), '/project/9');
  assert.equal(await piecePath(6, 1), '/project/6');
});
