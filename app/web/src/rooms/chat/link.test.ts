import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// link.ts is bundled with the command route replaced by a stand-in that records what it is asked.
const stubs: Record<string, string> = {
  '../../api/client': `export const applyCommand = async (...args) => { globalThis.asked.push(args); const a = globalThis.answers.shift(); if (a instanceof Error) throw a; return a; };`,
  '../workshop/model/benches': `export const unreachable = (e) => e.message === 'offline';`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./link.ts', import.meta.url))],
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { asked: unknown[][]; answers: unknown[] };
g.asked = [];
g.answers = [];
const { addLink, isLink, linkBody, linkTitle, parseStart, turnFor } =
  (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./link.ts');

test('only the site and video formats are links', () => {
  assert.deepEqual(['site', 'video', 'markdown'].map(isLink), [true, true, false]);
});

test('a start is seconds, m:ss or h:mm:ss; empty is the beginning; anything else is null', () => {
  assert.deepEqual(['', ' 90 ', '1:30', '1:02:03'].map(parseStart), [0, 90, 90, 3723]);
  for (const bad of ['-1', '1.5', 'a', '1:60', '1:', ':30', '1:2:3:4', '1e3']) assert.equal(parseStart(bad), null, bad);
});

test('a site is its address alone; a video is JSON, with a start only when there is one', () => {
  assert.equal(linkBody('site', '  https://example.org/a ', 0), 'https://example.org/a');
  assert.deepEqual(JSON.parse(linkBody('video', ' https://youtu.be/dQw4w9WgXcQ ', 0)), { url: 'https://youtu.be/dQw4w9WgXcQ' });
  assert.deepEqual(JSON.parse(linkBody('video', 'https://youtu.be/dQw4w9WgXcQ', 90)), { url: 'https://youtu.be/dQw4w9WgXcQ', start: 90 });
});

test('a title left empty is the host of the address, else the kind, cut to the limit', () => {
  assert.equal(linkTitle(' My page ', 'https://example.org/a', 'Site', 80), 'My page');
  assert.equal(linkTitle('', ' https://example.org/a', 'Site', 80), 'example.org');
  assert.equal(linkTitle('', 'not an address', 'Site', 80), 'Site');
  assert.equal(linkTitle('', 'https://example.org/a', 'Site', 7), 'example');
});

test("the link goes under the person's newest stored turn, and nowhere without one", () => {
  const talk = (...lines: [string, number?][]) => ({ lines: lines.map(([author, turn]) => ({ author, turn })) });
  const of = (...talks: ReturnType<typeof talk>[]) => turnFor(talks as unknown as Parameters<typeof turnFor>[0]);
  assert.equal(of(talk(['person', 1], ['ashley', 2]), talk(['person', 3], ['ashley', 4], ['person'])), 3);
  assert.equal(of(talk(['person', 1]), talk(['ashley', 2])), 1);
  assert.equal(of(talk(['ashley', 2])), null);
  assert.equal(of(), null);
});

test('adding sends one add command carrying the turn, and says how it ended', async () => {
  const piece = { kind: 'site', title: 'T', body: 'https://example.org' };
  g.answers.push({ seq: 1, piece_id: 7 }, { reason: 'bad_site' }, new Error('offline'), new Error('boom'));
  assert.deepEqual(await addLink(9, 505, piece), { ok: true, piece: 7 });
  assert.deepEqual(g.asked[0], [9, { type: 'add', ...piece }, 505]);
  assert.deepEqual(await addLink(9, 505, piece), { ok: false, why: 'bad_site' });
  assert.deepEqual(await addLink(9, 505, piece), { ok: false, why: 'unreachable' });
  assert.deepEqual(await addLink(9, 505, piece), { ok: false, why: 'failed' });
});
