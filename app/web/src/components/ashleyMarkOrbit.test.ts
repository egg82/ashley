import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bezier, orbitEasing, turnAt } from './ashleyMarkOrbit.ts';

test('a circle goes round at a constant angle per arc length, an ellipse does not', () => {
  assert.ok(Math.abs(turnAt(10, 10, 0.3) - 0.3) < 1e-3);
  assert.ok(Math.abs(turnAt(38, 11.5, 0.5) - 0.5) < 1e-3);
  // Near the ends of the long axis a turn covers little arc, so a tenth of the perimeter takes more than a tenth of a turn.
  assert.ok(turnAt(38, 11.5, 0.1) > 0.1 + 0.02);
});

test('the angle is monotonic and covers one turn', () => {
  let last = -1;
  for (let i = 0; i <= 100; i++) {
    const t = turnAt(33, 8, i / 100);
    assert.ok(t >= last);
    last = t;
  }
  assert.ok(Math.abs(last - 1) < 1e-3);
});

test('the easing carries progress 0 to 1 through linear() points', () => {
  const css = orbitEasing(38, 11.5, bezier(0.6, 0, 0.4, 1));
  const points = css.slice('linear('.length, -1).split(',').map(Number);
  assert.equal(points[0], 0);
  assert.equal(points[points.length - 1], 1);
  assert.ok(points.length > 32);
  assert.ok(points.every((p, i) => i === 0 || p >= points[i - 1]!));
});

test('the bezier is the CSS curve: slow at the ends, symmetric in the middle', () => {
  const ease = bezier(0.6, 0, 0.4, 1);
  assert.ok(ease(0.1) < 0.05);
  assert.ok(Math.abs(ease(0.5) - 0.5) < 1e-3);
});
