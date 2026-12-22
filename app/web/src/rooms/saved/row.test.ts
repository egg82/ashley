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

const calls: string[] = [];
globalThis.fetch = (async (input: string) => {
  calls.push(input);
  const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
  if (input === '/api/benches/9') return ok({ pieces: [], shelf: [] });
  if (input === '/api/saved?limit=50&bench_id=9') return ok({ saved: [{ piece_id: 7, newest_id: 8 }] });
  if (input === '/api/chats?limit=50&project=9') return ok({ chats: [{ id: 5 }, { id: 4 }] });
  if (input.startsWith('/api/chats/4/conversations')) return ok({ talks: [{ id: 1, turns: [{ id: 2, piece_ids: [7] }] }], next: null });
  if (input.startsWith('/api/chats/5/conversations')) return ok({ talks: [{ id: 3, turns: [{ id: 4, piece_ids: [8] }] }], next: null });
  return new Response('{}', { status: 500 });
}) as unknown as typeof fetch;

const built = await build({
  stdin: { contents: "export * from './row.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { chainOf, lineOf, openAt, pathTo } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./row');

const piece = (id: number, version_number = 1, version_of: number | null = null, changed_by = id) => (
  { id, version_number, version_of, changed_by, changed_at: '2026-12-01T10:00:00Z' }) as never;
const shape = (chain: { id: number; number: number }[]) => chain.map((v) => [v.id, v.number]);

test('a piece with no other version has a chain of itself, and its line carries no number', () => {
  const one = piece(1);
  const chain = chainOf(one, [one, piece(2)], []);
  assert.deepEqual(shape(chain), [[1, 1]]);
  assert.equal(lineOf('3D model', 1, chain.length), '3D model · Latest');
});

test('a chain reads the same from its newest and its oldest, the last made first, and its line names the version shown', () => {
  const all = [piece(1), piece(4, 3, 2), piece(2, 2, 1), piece(3)];
  for (const from of [all[0]!, all[1]!]) assert.deepEqual(shape(chainOf(from, all, [])), [[4, 3], [2, 2], [1, 1]]);
  assert.equal(lineOf('3D model', 3, 3), '3D model · v3 · Latest');
});

test('a branch is in the chain whichever end it is read from', () => {
  const all = [piece(1), piece(2, 2, 1), piece(3, 2, 1), piece(4, 3, 2)];
  for (const from of all) assert.deepEqual(shape(chainOf(from, all, [])), [[4, 3], [3, 2], [2, 2], [1, 1]]);
});

test('an archived version is listed and marked, and versions of a removed one still join', () => {
  const chain = chainOf(piece(2, 2, 1), [piece(2, 2, 1)], [piece(3, 2, 1)]);
  assert.deepEqual(chain.map((v) => [v.id, v.archived]), [[3, true], [2, false]]);
});

test('a lone version whose older one was removed keeps its number', () => {
  assert.equal(lineOf('Document', 2, 1), 'Document · v2 · Latest');
});

test('a version is dated as made until something changes it', () => {
  const [changed, made] = chainOf(piece(1), [piece(1), piece(2, 2, 1, 9)], []);
  assert.match(made!.when, /^Made /);
  assert.match(changed!.when, /^Changed /);
});

const kept = { save: { bench_id: 9, piece_id: 7, newest_id: 8 }, chat: 5 } as never;

test('the newest version opens in the chat the save names, with no read', async () => {
  calls.length = 0;
  assert.equal(await pathTo(kept, 8), '/chat/5#piece-8');
  assert.equal(openAt(kept), '/chat/5#piece-8');
  assert.deepEqual(calls, []);
});

test('an older version opens in the chat that draws it, which may be another', async () => {
  assert.equal(await pathTo(kept, 7), '/chat/4#piece-7');
});
