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

const built = await build({
  stdin: { contents: "export * from './row.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { chainOf } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./row');

const piece = (id: number, version_number = 1, version_of: number | null = null, changed_by = id) => (
  { id, version_number, version_of, changed_by, changed_at: '2026-12-01T10:00:00Z' }) as never;
const shape = (chain: { id: number; number: number }[]) => chain.map((v) => [v.id, v.number]);

test('a branch is in the chain whichever end it is read from', () => {
  const all = [piece(1), piece(2, 2, 1), piece(3, 2, 1), piece(4, 3, 2)];
  for (const from of all) assert.deepEqual(shape(chainOf(from, all, [])), [[4, 3], [3, 2], [2, 2], [1, 1]]);
});

test('an archived version is listed and marked, and versions of a removed one still join', () => {
  const chain = chainOf(piece(2, 2, 1), [piece(2, 2, 1)], [piece(3, 2, 1)]);
  assert.deepEqual(chain.map((v) => [v.id, v.archived]), [[3, true], [2, false]]);
});
