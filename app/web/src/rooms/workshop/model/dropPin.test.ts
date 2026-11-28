import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Outcome } from './bench.ts';
import { dropPins, under } from './dropPin.ts';

const kept = (piece: number | null): Outcome => ({ ok: true, piece });
const refused: Outcome = { ok: false, why: 'unsupported' };

test('the bench point under a drop is where the camera draws it, from the viewport corner', () => {
  const view = { w: 1000, h: 600 };
  assert.deepEqual(under({ x: 0, y: 0, z: 1 }, view, { x: 100, y: 50 }, { x: 600, y: 350 }), { x: 0, y: 0 });
  assert.deepEqual(under({ x: 200, y: -40, z: 2 }, view, { x: 100, y: 50 }, { x: 700, y: 350 }), { x: 250, y: -40 });
});

test('a dropped file is pinned at the drop point, and several fan out from it, skipping what was refused', () => {
  const pins = dropPins([kept(7), refused, kept(null), kept(9)], { x: 120.4, y: -35.6 });
  assert.deepEqual(pins, [{ piece: 7, pin: { x: 120, y: -36 } }, { piece: 9, pin: { x: 148, y: -8 } }]);
  assert.deepEqual(dropPins([refused], { x: 0, y: 0 }), []);
});
