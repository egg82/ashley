import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Cam } from '../model/camera.ts';
import { panGesture } from './panGesture.ts';

function pointer(type: string, x: number, y: number, extra: object = {}): PointerEvent {
  return Object.assign(new Event(type), { clientX: x, clientY: y, button: 0, pointerId: 1, ...extra }) as unknown as PointerEvent;
}
function target(): HTMLElement {
  return Object.assign(new EventTarget(), { setPointerCapture() {} }) as unknown as HTMLElement;
}

test('a drag moves the camera live each move but commits once, at the release', () => {
  const el = target();
  const live: Cam[] = [];
  const done: Cam[] = [];
  panGesture(el, pointer('pointerdown', 100, 100), { x: 0, y: 0, z: 2 }, (c) => live.push(c), (c) => done.push(c));
  for (let i = 1; i <= 50; i++) el.dispatchEvent(pointer('pointermove', 100 + i * 4, 100));
  assert.equal(live.length, 50);
  assert.equal(done.length, 0);
  el.dispatchEvent(pointer('pointerup', 300, 100));
  assert.deepEqual(done, [{ x: -100, y: 0, z: 2 }]);
  assert.deepEqual(live.at(-1), done[0]);
  el.dispatchEvent(pointer('pointermove', 400, 100));
  assert.equal(live.length, 50, 'a move after the release is not the drag\'s');
});

test('another button does not start a drag', () => {
  const el = target();
  const live: Cam[] = [];
  panGesture(el, pointer('pointerdown', 0, 0, { button: 2 }), { x: 0, y: 0, z: 1 }, (c) => live.push(c), () => undefined);
  el.dispatchEvent(pointer('pointermove', 10, 10));
  assert.equal(live.length, 0);
});
