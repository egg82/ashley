import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { documentElement: { dataset: {} }, querySelector: () => null, getElementById: () => null },
});

// stage.ts and versions.ts over a chat store whose pieces can arrive.
const stubs: Record<string, string> = {
  './openChat': `import { signal } from '@preact/signals'; export const piecesById = signal(new Map()); export const summary = { value: { id: 5 } }; export const talks = { value: [] };`,
};
const resolveDir = fileURLToPath(new URL('.', import.meta.url));
const built = await build({
  stdin: { contents: "export * from './versions.ts'; export * from './stage.ts'; export { piecesById } from './openChat';", resolveDir, loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js', resolveDir }));
  } }],
});
const s = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./versions') & typeof import('./stage') & { piecesById: { value: Map<number, unknown> } };

const piece = (id: number, version_number: number, version_of: number | null, title = 'Bracket') => ({ id, title, version_number, version_of }) as never;
const hold = (...all: never[]) => { s.piecesById.value = new Map(all.map((p: { id: number }) => [p.id, p])); };
const v1 = piece(1, 1, null), v2 = piece(2, 2, 1), v3 = piece(3, 3, 2), other = piece(9, 1, null, 'Notes');

/** What is on the stage, and where Earlier and Later lead from it; the chat's own results are v1 and the notes. */
function stage(): [number, number | undefined, number | undefined] {
  const shown = s.staged(s.piecesById.value as never, [v1, other], s.chosen.value, v1) as { id: number; version_of: number | null };
  return [shown.id, s.olderOf(shown as never)?.id, s.newerOf.value.get(shown.id)?.id];
}
const press = (id: number) => { s.chosen.value = s.pickOf(id, v1); };

test('stepping goes along the chain and stops at its ends, to versions the chat never made a result of', () => {
  hold(v1, v2, other);
  s.chosen.value = null;
  assert.deepEqual(stage(), [1, undefined, 2]);
  press(2);
  assert.deepEqual(stage(), [2, 1, undefined]);
  press(1);
  assert.equal(s.chosen.value, null);
});

test('a newer version arriving leaves an older one on the stage, and Later reaches it', () => {
  hold(v1, v2, other);
  press(2);
  hold(v1, v2, v3, other);
  assert.deepEqual(stage(), [2, 1, 3]);
});

test('a piece says its version only when it has another', () => {
  assert.equal(s.versionSays(other, undefined, undefined), null);
  assert.equal(s.versionSays(v1, undefined, v2), 'v1');
  assert.equal(s.versionSays(v2, v1, undefined), 'v2, from v1');
  assert.equal(s.versionSays(v2, undefined, undefined), 'v2');
});

test('chips that share a title say their version', () => {
  assert.equal(s.chipVersion(v2, [v1, v2, other]), 'v2');
  assert.equal(s.chipVersion(other, [v1, v2, other]), null);
});
