import assert from 'node:assert/strict';
import { test } from 'node:test';
import { GESTURES } from './faceData.ts';
import { gestureOffset } from './gestures.ts';

test('every gesture starts and ends with the head where it was', () => {
  for (const g of GESTURES) {
    for (const p of [0, 1]) {
      const o = gestureOffset(g, p);
      assert.ok(Math.abs(o.roll) + Math.abs(o.yaw) + Math.abs(o.pitch) < 1e-9, `${g} at ${p}`);
    }
  }
});

test('a nod moves the head up and down, a shake side to side, a tilt rolls it', () => {
  const peak = (g: (typeof GESTURES)[number], axis: 'roll' | 'yaw' | 'pitch') =>
    Math.max(...Array.from({ length: 101 }, (_, i) => Math.abs(gestureOffset(g, i / 100)[axis])));
  assert.ok(peak('nod', 'pitch') > 0.1 && peak('nod', 'yaw') === 0);
  assert.ok(peak('shake', 'yaw') > 0.1 && peak('shake', 'pitch') === 0);
  assert.ok(peak('tilt', 'roll') > 0.1 && peak('tilt', 'roll') < 0.2);
});
