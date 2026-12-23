import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type { BenchPiece } from '../../api/types';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
});
const built = await build({
  stdin: { contents: "export * from './results.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { newestResults } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./results');

const piece = (id: number, day: number, version_of: number | null = null) =>
  ({ id, version_of, changed_at: `2026-12-${String(day).padStart(2, '0')}T10:00:00Z`, changed_by: id }) as unknown as BenchPiece;
const ids = (...pieces: BenchPiece[]) => newestResults(pieces).map((p) => p.id);

test('every piece is a result, whoever made it, the last changed first', () => {
  assert.deepEqual(ids(piece(1, 3), piece(2, 9), piece(3, 6)), [2, 3, 1]);
});

test('only the newest version of a thing is listed, its branches counted as versions of it', () => {
  assert.deepEqual(ids(piece(1, 1), piece(2, 2, 1), piece(3, 3, 1), piece(4, 1)), [3, 4]);
});

test('a version whose first one was removed is still listed', () => {
  assert.deepEqual(ids(piece(5, 2, 1)), [5]);
});
