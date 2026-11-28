import assert from 'node:assert/strict';
import { test } from 'node:test';
import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import type * as Slot from './slot.ts';

const built = await build({
  entryPoints: [fileURLToPath(new URL('./slot.ts', import.meta.url))],
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', external: ['preact/hooks'],
  plugins: [{ name: 'hooks', setup(b) {
    b.onResolve({ filter: /^preact\/hooks$/ }, (a) => ({ path: a.path, namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const useState = () => []; export const useEffect = () => {};', loader: 'js' }));
  } }],
});
const { findSlot, watchSlot, SLOT } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof Slot;

// a page reduced to what the finder reads: the spots in document order, and the observer a change calls
function page(spots: string[]) {
  const doc = { spots, body: {} as Node, querySelector: (sel: string) => (sel === SLOT ? ((doc.spots[0] ?? null) as unknown as Element | null) : null) };
  let mutate = (): void => {};
  let stopped = false;
  const observe = (f: () => void) => { mutate = f; return { observe() {}, disconnect() { stopped = true; } }; };
  return { doc, observe, change: (next: string[]) => { doc.spots = next; mutate(); }, stopped: () => stopped };
}

test('no slot means the corner, a slot means it, and the first of several wins', () => {
  assert.equal(findSlot(page([]).doc), null);
  assert.equal(findSlot(page(['bench', 'desk']).doc), 'bench');
});

test('a slot that appears or disappears while the card is open moves it', () => {
  const p = page([]);
  const seen: unknown[] = [];
  const stop = watchSlot(p.doc, p.observe, (s) => seen.push(s));
  p.change(['bench']);
  p.change(['bench']); // unrelated page change: same slot, no move
  p.change(['desk', 'bench']);
  p.change([]);
  assert.deepEqual(seen, ['bench', 'desk', null]);
  stop();
  assert.equal(p.stopped(), true);
});
