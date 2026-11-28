import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, { matchMedia: () => ({ matches: false }), location: { search: '' }, document: { documentElement: { dataset: {} } } });
const built = await build({
  entryPoints: [fileURLToPath(new URL('./anchor.ts', import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
});
const { anchorId } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./anchor.ts');

test('a hash names the element id after it, and no hash names none', () => {
  assert.equal(anchorId('#push'), 'push');
  assert.equal(anchorId('#quiet%20hours'), 'quiet hours');
  assert.equal(anchorId(''), null);
  assert.equal(anchorId('#'), null);
  assert.equal(anchorId('#%E0%A4%A'), null);
});
