import assert from 'node:assert/strict';
import { test } from 'node:test';
import { framing } from '../model/camera.ts';
import { CANVAS_INSET, insetFor, INTERRUPT, slotRect, TALK_H, VOICE_BAR } from './inset.ts';

test('the inset keeps the voice bar clear along the foot, with a margin', () => {
  assert.ok(TALK_H >= VOICE_BAR.gap + VOICE_BAR.h);
  assert.ok(CANVAS_INSET.bottom > VOICE_BAR.gap + VOICE_BAR.h);
});

test('a piece framed near the foot is drawn above the voice bar', () => {
  for (const view of [{ w: 1440, h: 900 }, { w: 520, h: 900 }]) {
    const card = { x: 0, y: 0, w: 300, h: 600 };
    const cam = framing([card], view, 0, 1, CANVAS_INSET);
    const foot = (card.y + card.h - cam.y) * cam.z + view.h / 2;
    assert.ok(foot <= view.h - (VOICE_BAR.gap + VOICE_BAR.h), `foot ${foot} is under the bar in ${view.w} wide`);
  }
});

test('with no card the inset is the canvas inset', () => {
  assert.deepEqual(insetFor(false, { w: 1440, h: 900 }), CANVAS_INSET);
});

test('with a card open the right inset covers the slot and nothing else changes', () => {
  for (const view of [{ w: 1440, h: 900 }, { w: 700, h: 800 }]) {
    const open = insetFor(true, view);
    assert.deepEqual({ ...open, right: 0 }, { ...CANVAS_INSET, right: 0 });
    assert.ok(view.w - open.right >= 0 && view.w - open.right < slotRect(view).x, `clear of the slot in ${view.w} wide`);
  }
});

test('a piece framed with the card open is drawn left of it', () => {
  const view = { w: 1440, h: 900 };
  const card = { x: 0, y: 0, w: 900, h: 300 };
  const cam = framing([card], view, 0, 1, insetFor(true, view));
  const right = (card.x + card.w - cam.x) * cam.z + view.w / 2;
  assert.ok(right <= slotRect(view).x, `right edge ${right} is under the slot`);
});

test('the slot sits above the shelf button, inside the viewport, and narrows with it', () => {
  const wide = slotRect({ w: 1440, h: 900 });
  assert.equal(wide.w, INTERRUPT.w);
  assert.equal(wide.x + wide.w, 1440 - INTERRUPT.right);
  assert.equal(wide.y + wide.h, 900 - INTERRUPT.bottom);
  assert.ok(slotRect({ w: 300, h: 900 }).w < INTERRUPT.w);
});
