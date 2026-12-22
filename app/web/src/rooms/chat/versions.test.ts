import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { documentElement: { dataset: {} }, querySelector: () => null, getElementById: () => null },
});

// versions.ts is bundled with the chat store replaced by plain values.
const stubs: Record<string, string> = {
  './openChat': `export const piecesById = { value: globalThis.held }; export const summary = { value: { id: 5 } }; export const talks = { get value() { return globalThis.talked; } };`,
};
const built = await build({
  stdin: { contents: "export * from './versions.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { held: Map<number, unknown>; talked: unknown[] };
const piece = (id: number, version_number: number, version_of: number | null) => [id, { id, version_number, version_of }] as const;
g.held = new Map([piece(1, 1, null), piece(2, 2, 1), piece(3, 2, 1), piece(4, 3, 2)]);
g.talked = [
  { lines: [{ author: 'person', turn: 10 }, { author: 'ashley', turn: 11 }] },
  { lines: [{ author: 'person', turn: 20 }, { author: 'ashley', turn: 21 }, { author: 'person' }] },
];
const v = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./versions');

test('an older version points to the newest made from it: the highest version, then the latest made', () => {
  assert.equal(v.newerOf.value.get(1)?.id, 3);
  assert.equal(v.newerOf.value.get(2)?.id, 4);
  assert.equal(v.newerOf.value.get(4), undefined);
});

test('a version finds the one it was made from, and the first finds none', () => {
  assert.equal(v.olderOf({ id: 4, version_of: 2 } as never)?.id, 2);
  assert.equal(v.olderOf({ id: 1, version_of: null } as never), undefined);
});

test('only text a person types takes an edit as a new version', () => {
  const kind = (family: string, format: string) => ({ family, format }) as never;
  assert.equal(v.takesEdit(kind('stored', 'markdown')), true);
  assert.equal(v.takesEdit(kind('stored', 'code')), true);
  assert.equal(v.takesEdit(kind('stored', 'reader')), false);
  assert.equal(v.takesEdit(kind('large', 'image')), false);
  assert.equal(v.takesEdit(undefined), false);
});

test('the turn a version goes under is the person\u2019s newest stored one', () => {
  assert.equal(v.ownTurn(), 20);
  g.talked = [{ lines: [{ author: 'person' }] }];
  assert.equal(v.ownTurn(), null);
});
