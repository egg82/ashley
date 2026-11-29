import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Cam, View } from '../model/camera.ts';
import { slotRect } from './inset.ts';
import { clearOfSlot, glideBack } from './slotGlide.ts';

const view: View = { w: 1440, h: 900 };
const cam: Cam = { x: 0, y: 0, z: 1 };
const slot = slotRect(view);
/** A bench box that is drawn at screen rect (x, y, w, h) under `cam`. */
const at = (x: number, y: number, w: number, h: number) => ({ x: x - view.w / 2, y: y - view.h / 2, w, h });

test('a piece clear of the slot does not move the camera', () => {
  assert.equal(clearOfSlot(cam, view, at(200, 200, 400, 300)), null);
  assert.equal(clearOfSlot(cam, view, at(slot.x - 300, slot.y - 100, 280, 80)), null);
});

test('a piece that meets the slot glides clear by the shorter way', () => {
  const box = at(slot.x - 100, slot.y - 40, 300, 200);
  const to = clearOfSlot(cam, view, box)!;
  assert.ok(to, 'a glide');
  assert.equal(to.z, cam.z);
  const left = (box.x - to.x) * to.z + view.w / 2 + box.w * to.z;
  const foot = (box.y - to.y) * to.z + view.h / 2 + box.h * to.z;
  assert.ok(left <= slot.x || foot <= slot.y, `still under the slot: right ${left} foot ${foot}`);
  assert.ok(to.y > cam.y, 'a small overlap in y goes up, the shorter way');
  assert.equal(to.x, cam.x);
});

test('a piece with no way clear that stays on screen does not glide', () => {
  assert.equal(clearOfSlot(cam, view, at(0, 60, view.w, view.h - 80)), null);
});

test('the glide is a pure shift: the piece keeps its size', () => {
  const z2 = { ...cam, z: 2 };
  const to = clearOfSlot(z2, view, { x: 300, y: 100, w: 150, h: 100 })!;
  assert.equal(to.z, 2);
});

test('the camera goes back to where it was when it is still where the glide left it', () => {
  const glide = { from: cam, to: { x: 40, y: 0, z: 1 } };
  assert.deepEqual(glideBack({ ...glide.to }, glide), cam);
});

test('the camera does not go back when the person moved it meanwhile', () => {
  const glide = { from: cam, to: { x: 40, y: 0, z: 1 } };
  assert.equal(glideBack({ x: 90, y: 0, z: 1 }, glide), null);
  assert.equal(glideBack({ x: 40, y: 0, z: 1.2 }, glide), null);
});

test('with no glide taken there is nothing to go back to', () => {
  assert.equal(glideBack(cam, null), null);
});

test('on a phone a piece under the top card glides down, if it still clears the voice bar', () => {
  const phone: View = { w: 390, h: 700 };
  const s = slotRect(phone);
  const box = { x: 20 - phone.w / 2, y: s.y + 20 - phone.h / 2, w: 300, h: 120 };
  const to = clearOfSlot(cam, phone, box)!;
  assert.ok(to.y < cam.y, 'the camera moves up so the piece goes down');
  assert.ok((box.y - to.y) + phone.h / 2 >= s.y + s.h);
  assert.equal(clearOfSlot(cam, phone, { ...box, h: 400 }), null);
});
