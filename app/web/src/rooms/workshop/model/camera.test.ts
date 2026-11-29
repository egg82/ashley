import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CANVAS_INSET } from '../canvas/inset.ts';
import { framing, lookAt, onScreen, openingZoom, panBy, tallFraming, toBench, visibleBox, panTransform, worldTransform, zoomTransform, Z_MAX, zoomAt, type Cam } from './camera.ts';

const V = { w: 1200, h: 700 };
const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-6, `${a} vs ${b}`);

test('a bench opens at zoom 1 on a laptop and closer on a garage screen, never past 1.5', () => {
  assert.equal(openingZoom({ w: 1000, h: 640 }), 1);
  assert.ok(openingZoom({ w: 2500, h: 1300 }) > 1.4);
  assert.equal(openingZoom({ w: 8000, h: 5000 }), 1.5);
});

test('zooming about a point keeps the bench point under it', () => {
  const cam: Cam = { x: 100, y: -40, z: 1 };
  const s = { x: 900, y: 120 };
  const before = toBench(cam, V, s);
  const after = zoomAt(cam, 1.2, s, V, 0.5);
  const there = toBench(after, V, s);
  near(there.x, before.x);
  near(there.y, before.y);
  assert.equal(after.z, 1.2);
});

test('zoom is held between the floor given and Z_MAX', () => {
  const cam: Cam = { x: 0, y: 0, z: 1 };
  assert.equal(zoomAt(cam, 0.01, { x: 0, y: 0 }, V, 0.6).z, 0.6);
  assert.equal(zoomAt(cam, 100, { x: 0, y: 0 }, V, 0.6).z, Z_MAX);
});

test('a pan moves the bench with the pointer, at any zoom', () => {
  const cam: Cam = { x: 0, y: 0, z: 2 };
  const moved = panBy(cam, { x: 100, y: -50 });
  assert.deepEqual(moved, { x: -50, y: 25, z: 2 });
});

test('the world transform puts the camera point at the middle of the viewport', () => {
  assert.equal(worldTransform({ x: 10, y: 20, z: 2 }, V), 'translate(580px, 310px) scale(2)');
  assert.equal(panTransform({ x: 10, y: 20, z: 2 }, V), 'translate(580px, 310px)');
  assert.equal(zoomTransform({ x: 10, y: 20, z: 2 }), 'scale(2)');
});

test('a framing fits everything with a margin, capped, and centres what is too big at the floor', () => {
  const boxes = [{ x: -500, y: -100, w: 200, h: 100 }, { x: 300, y: 50, w: 200, h: 100 }];
  const f = framing(boxes, V, 0.3, 1);
  assert.equal(f.x, 0);
  assert.equal(f.y, 25);
  assert.ok(f.z * 1000 <= V.w - 96 + 1e-9);
  assert.equal(framing(boxes, { w: 3000, h: 3000 }, 0.3, 1).z, 1, 'never closer than the cap');
  const huge = [{ x: 0, y: 0, w: 100000, h: 100 }];
  assert.deepEqual(framing(huge, V, 0.5, 1), { x: 50000, y: 50, z: 0.5 });
});

test('a focus change frames the first set that fits, else the focus alone', () => {
  const focus = { x: 0, y: 0, w: 300, h: 200 };
  const near1 = { x: 400, y: 0, w: 300, h: 200 };
  const far = { x: 3000, y: 0, w: 300, h: 200 };
  assert.deepEqual(lookAt([[focus, near1]], focus, V, 1), { x: 350, y: 100, z: 1 });
  assert.deepEqual(lookAt([[focus, far], [focus, near1]], focus, V, 1), { x: 350, y: 100, z: 1 });
  const leaned = lookAt([[focus, far]], focus, V, 1);
  assert.equal(leaned.y, 100);
  assert.equal(leaned.x, 150 + (1200 - 96 - 300) / 2, 'leans toward the neighbours as far as keeps the focus on screen');
  assert.ok(leaned.x - (1200 - 96) / 2 <= focus.x + 1e-9, 'the focus still shows');
});

test('a box is on screen when its header shows', () => {
  const cam: Cam = { x: 0, y: 0, z: 1 };
  assert.ok(onScreen(cam, V, { x: 0, y: 0, w: 100, h: 100 }));
  assert.ok(!onScreen(cam, V, { x: 2000, y: 0, w: 100, h: 100 }));
  assert.ok(!onScreen(cam, V, { x: 0, y: 340, w: 100, h: 100 }), 'its header is below the bottom edge');
});

test('an inset keeps what is framed out from under the toolbar: it is centred in what the inset leaves', () => {
  const inset = { top: 60, right: 20, bottom: 20, left: 20 };
  const focus = { x: 0, y: 0, w: 300, h: 200 };
  const cam = lookAt([[focus]], focus, V, 1, inset);
  const seen = visibleBox(cam, V, inset);
  assert.ok(seen.x <= focus.x && seen.y <= focus.y && seen.x + seen.w >= focus.x + focus.w && seen.y + seen.h >= focus.y + focus.h);
  near(seen.x + seen.w / 2, 150);
  near(seen.y + seen.h / 2, 100);
  const tall = { x: 0, y: 0, w: 100, h: 615 };
  const f = framing([tall], V, 0.1, 5, inset);
  const shown = visibleBox(f, V, inset);
  assert.ok(shown.y <= 1e-9 && shown.y + shown.h >= 615 - 1e-9, 'all of it shows below the toolbar');
  near(f.z, (700 - 80) / 615);
});

test('a tall framing grows the page to the bench, and gives up where the cards would not read', () => {
  const boxes = [{ x: -400, y: -100, w: 300, h: 200 }, { x: 100, y: 900, w: 300, h: 200 }];
  const t = tallFraming(boxes, 1280, 800, 2400, 1.2, { top: 32, right: 32, bottom: 32, left: 32 })!;
  assert.ok(t.view.h > 800 && t.view.h <= 2400);
  assert.ok(t.cam.z >= 1 && t.cam.z <= 1.2);
  assert.equal(tallFraming([{ x: 0, y: 0, w: 300, h: 200 }], 1280, 800, 2400, 1, { top: 0, right: 0, bottom: 0, left: 0 })!.view.h, 800, 'a small bench keeps the least height');
  assert.equal(tallFraming([{ x: 0, y: 0, w: 5000, h: 100 }], 1280, 800, 2400, 1.2), null, 'too wide to read');
  assert.equal(tallFraming([{ x: 0, y: 0, w: 100, h: 9000 }], 1280, 800, 2400, 1.2), null, 'too tall to read');
});

test('when no set of neighbours fits, a piece below the goal is still kept whole above the voice bar', () => {
  const goal = { x: -190, y: -56, w: 380, h: 112 };
  const piece = { x: -150, y: 75, w: 300, h: 138 };
  const far = [{ x: -900, y: -700, w: 440, h: 300 }, { x: 600, y: 900, w: 440, h: 300 }];
  for (const v of [{ w: 1440, h: 826 }, { w: 520, h: 826 }]) {
    const z = 1.18;
    const cam = lookAt([[goal, piece, ...far], [piece, ...far]], piece, v, z, CANVAS_INSET);
    const top = (piece.y - cam.y) * z + v.h / 2;
    assert.ok(top >= CANVAS_INSET.top, `top ${top} in ${v.w} wide`);
    assert.ok(top + piece.h * z <= v.h - CANVAS_INSET.bottom, `bottom ${top + piece.h * z} in ${v.w} wide`);
  }
});
