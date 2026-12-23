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

const piece = (id: number, title: string, kind = 'document', extra: object = {}) => ({
  id, kind, title, body: 'x', version_number: 1, version_of: null, changed_by: id, changed_at: '2026-12-01T10:00:00Z', file: null, placement: { order: id }, ...extra,
});
const save = (id: number, bench_id: number, piece_id: number, newest_id: number, chat_id: number | null) => ({ id, bench_id, piece_id, newest_id, chat_id, saved_at: '2026-12-01T10:00:00Z' });
const calls: string[] = [];
let refuse: string | null = null;
const KEPT = [save(3, 9, 7, 8, 5), save(2, 4, 5, 5, null)];
let saves = KEPT;
globalThis.fetch = (async (input: string, init?: { method?: string; body?: string }) => {
  calls.push(`${init?.method ?? 'GET'} ${input}${init?.body ? ` ${init.body}` : ''}`);
  const ok = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
  if (input.startsWith('/api/saved')) return ok({ saved: saves, next_before: null });
  if (input === '/api/benches/9') return ok({ bench: { id: 9, bench_listed: true }, pieces: [piece(8, 'Load notes v2', 'document', { version_number: 2, version_of: 7 })], shelf: [piece(7, 'Load notes')], links: [], saved: [] });
  if (input === '/api/benches/4') return ok({ bench: { id: 4, bench_listed: true }, pieces: [piece(5, 'Garden plan', 'code')], shelf: [], saved: [] });
  if (input === '/api/benches/6') return ok({ bench: { id: 6, bench_listed: false }, pieces: [piece(1, 'Quick sum')], shelf: [], saved: [] });
  if (input === '/api/chats?limit=1&project=6') return ok({ chats: [{ id: 12 }], next: null });
  if (input.startsWith('/api/chats?')) return ok({ chats: [], next: null });
  if (input === '/api/workshop/kinds') return ok({ kinds: [{ name: 'document', label: 'Document' }] });
  if (input.endsWith('/commands')) return refuse ? ok({ reason: refuse }, 409) : ok({ piece_id: 7 });
  return ok({}, 404);
}) as unknown as typeof fetch;

const built = await build({
  stdin: { contents: "export * from './saved.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const saved = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./saved');

const rowBuilt = await build({
  stdin: { contents: "export * from './row.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { openAt } = (await import(`data:text/javascript;base64,${Buffer.from(rowBuilt.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./row');

test('each save shows its newest version, with its kind, and the chat that draws it', async () => {
  calls.length = 0;
  await saved.loadKept(null);
  assert.equal(saved.read.value, true);
  assert.deepEqual(saved.kept.value.map((k) => [k.title, k.kind, k.number, k.versions.map((v) => v.id), k.chat]), [['Load notes v2', 'Document', 2, [8, 7], 5], ['Garden plan', 'code', 1, [5], null]]);
  assert.deepEqual(saved.kept.value.map(openAt), ['/chat/5#piece-8', '/project/4']);
  assert.deepEqual(calls.filter((c) => c.startsWith('GET /api/chats')), []);
});

test('two saves of one project open their own chats, and a bench that is no project falls back to its chat', async () => {
  calls.length = 0;
  saves = [save(5, 9, 7, 8, 5), save(4, 9, 8, 8, 6), save(1, 6, 1, 1, null)];
  await saved.loadKept(null);
  saves = KEPT;
  assert.deepEqual(saved.kept.value.map(openAt), ['/chat/5#piece-8', '/chat/6#piece-8', '/chat/12#piece-1']);
  assert.deepEqual(calls.filter((c) => c.startsWith('GET /api/chats')), ['GET /api/chats?limit=1&project=6']);
});

test('a bench is asked for its own saves only, and a chat with no bench asks for none', async () => {
  calls.length = 0;
  await saved.loadKept(9);
  assert.ok(calls.includes('GET /api/saved?limit=50&bench_id=9'));
  calls.length = 0;
  await saved.loadKept('none');
  assert.deepEqual(calls, []);
  assert.deepEqual(saved.kept.value, []);
});

test('saving sends the command on the piece\'s bench; a repeat of the state asked for counts as taken, another refusal does not', async () => {
  calls.length = 0;
  assert.equal(await saved.setSaved(9, 7, true), true);
  assert.ok(calls.includes('POST /api/benches/9/commands {"type":"save","piece_id":7}'));
  refuse = 'already_saved';
  assert.equal(await saved.setSaved(9, 7, true), true);
  assert.equal(await saved.setSaved(9, 7, false), false);
  refuse = 'no_such_piece';
  assert.equal(await saved.setSaved(9, 7, true), false);
});

const thumbs = await build({
  stdin: { contents: "export * from './thumb.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
});
const { thumbOf } = (await import(`data:text/javascript;base64,${Buffer.from(thumbs.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./thumb');

const shown = (extra: object, kind: object | undefined) => thumbOf({ body: 'x', file: null, last_run: null, ...extra } as never, kind as never);
const MODEL = { format: 'code', language: 'build123d' };
const run = (artifacts: object[]) => ({ last_run: { run_id: 3, run_output: { artifacts } } });
const glb = { name: 'out/model.glb', url: '/m.glb' };

test('a model with a kept GLB, a diagram, a chart and an image file each show their picture', () => {
  assert.deepEqual(shown(run([glb]), MODEL), { is: 'model', url: '/m.glb', runId: 3 });
  assert.deepEqual(shown({ body: 'graph TD; a-->b' }, { format: 'diagram' }), { is: 'diagram', body: 'graph TD; a-->b' });
  const chart = JSON.stringify({ type: 'bar', x: { type: 'category', label: 'Wood', unit: '' }, y: { label: 'Boards', unit: '' }, series: [{ name: 'Ben', points: [['oak', 2]] }] });
  assert.deepEqual(shown({ body: chart }, { format: 'chart' }), { is: 'chart', body: chart });
  assert.deepEqual(shown({ file: { image: true, url: '/p.png' } }, { format: 'image' }), { is: 'image', url: '/p.png' });
});

test('a checklist shows its items, and one with none is the glyph tile', () => {
  const body = '{"items":[{"id":1,"text":"Oil","done":false}]}';
  assert.deepEqual(shown({ body }, { format: 'checklist' }), { is: 'checklist', body });
  assert.deepEqual(shown({ body: '{"items":[]}' }, { format: 'checklist' }), { is: 'glyph' });
});

test('a piece with words shows the first of them', () => {
  const text = (lines: string[], mono = false) => ({ is: 'text', lines, mono });
  assert.deepEqual(shown({ body: '## Plan\n\nA **stiff** board\n- studs' }, { format: 'markdown' }), text(['Plan', 'A stiff board', 'studs']));
  assert.deepEqual(shown({ body: 'a\n\n  b\n1\n2\n3\n4\n5' }, { format: 'code' }), text(['a', '  b', '1', '2', '3', '4'], true));
  assert.deepEqual(shown({ body: JSON.stringify({ triggers: [{ trigger: 'sun', event: 'sunset' }] }) }, { format: 'automation' }), text(['At sunset']));
  assert.deepEqual(shown({ body: '{"event":"balcony_dry"}' }, { format: 'wake' }), text(['When the house sends balcony dry']));
  assert.deepEqual(shown({ recipe: { name: 'Soup', ingredients: [1, 2] } }, { format: 'recipe' }), text(['Soup', '2 ingredients']));
  assert.deepEqual(shown({ body: 'https://example.org/a', site: { title: 'Oil' } }, { format: 'site' }), text(['Oil']));
  assert.deepEqual(shown({ body: 'https://example.org/a', site: { title: '' } }, { format: 'site' }), text(['example.org/a']));
  const items = [{ name: 'rear_gap', value: 15, unit: 'mm', source: 'stated' }];
  assert.deepEqual(shown({ body: JSON.stringify({ items }) }, { format: 'facts' }), { is: 'table', head: null, rows: [['Rear gap', '15 mm']] });
});

test('a kept text file is read for its tile', () => {
  const file = { image: false, url: '/f', name: 'a.py', media_type: 'text/plain' };
  assert.deepEqual(shown({ id: 4, piece_version: 2, file }, { format: 'file' }),
    { is: 'file', url: '/f', shown: { as: 'code', language: 'python' }, key: '4:2' });
});

test('a picture or a preview with nothing to show is the glyph tile', () => {
  const tiles = [
    shown({}, undefined),
    shown({ body: ' ' }, { format: 'markdown' }),
    shown({ body: '{}' }, { format: 'automation' }),
    shown({ body: '{"items":[]}' }, { format: 'facts' }),
    shown({}, { format: 'job' }),
    shown({}, MODEL),
    shown(run([]), MODEL),
    shown(run([{ ...glb, url: null }]), MODEL),
    shown({ body: ' ' }, { format: 'diagram' }),
    shown({ body: 'xychart-beta' }, { format: 'chart' }),
    shown({ file: { image: true, url: null, name: 'a.png', media_type: 'image/png' } }, { format: 'image' }),
    shown({ file: { image: false, url: '/a.pdf', name: 'a.pdf', media_type: 'application/pdf' } }, { format: 'file' }),
  ];
  assert.deepEqual(tiles, tiles.map(() => ({ is: 'glyph' })));
});
