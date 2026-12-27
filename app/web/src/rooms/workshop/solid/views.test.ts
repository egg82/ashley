import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { SIDES, VIEWS, cellOf, extentText, sideNamed } from './views.ts';

test('each side looks from its own axis, and an unknown name is no side', () => {
  const from = { front: [0, -1, 0], back: [0, 1, 0], right: [1, 0, 0], left: [-1, 0, 0], top: [0, 0, 1], bottom: [0, 0, -1] };
  for (const [name, toward] of Object.entries(from)) assert.deepEqual(sideNamed(name)?.toward, toward, name);
  assert.deepEqual([sideNamed('front')?.up, sideNamed('top')?.up], [[0, 0, 1], [0, 1, 0]]);
  for (const v of VIEWS) assert.equal(sideNamed(v.id), v);
  assert.equal(sideNamed('sideways'), null);
  assert.equal(sideNamed(null), null);
});

test('an extent is millimetres, whole from a hundred up and one decimal below', () => {
  assert.equal(extentText([120, 80, 40]), '120 × 80 × 40 mm');
  assert.equal(extentText([71, 62.04, 28.26]), '71 × 62 × 28.3 mm');
  assert.equal(extentText([100.4, 9.96, 0.04]), '100 × 10 × 0 mm');
});

test('the sides she may ask for are the ids the server accepts, in the server\'s order', () => {
  const served: unknown = JSON.parse(readFileSync(new URL('../../../../../ashley/looks/views.json', import.meta.url), 'utf8'));
  assert.deepEqual(SIDES.map((s) => s.id), served);
});

test('one view fills the canvas, and four views tile it top row first', () => {
  assert.deepEqual(cellOf(0, 800, 600, true), { x: 0, y: 0, w: 800, h: 600 });
  assert.deepEqual([0, 1, 2, 3].map((i) => cellOf(i, 800, 600, false)), [
    { x: 0, y: 300, w: 400, h: 300 },
    { x: 400, y: 300, w: 400, h: 300 },
    { x: 0, y: 0, w: 400, h: 300 },
    { x: 400, y: 0, w: 400, h: 300 },
  ]);
});
