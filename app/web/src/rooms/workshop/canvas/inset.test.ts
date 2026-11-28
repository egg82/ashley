import assert from 'node:assert/strict';
import { test } from 'node:test';
import { framing } from '../model/camera.ts';
import { CANVAS_INSET, TALK_H, VOICE_BAR } from './inset.ts';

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
