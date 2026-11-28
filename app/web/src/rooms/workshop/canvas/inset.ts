// What the page draws over the canvas's edges, which the camera keeps clear when it frames something. Pure, so the
// voice bar's CSS (`BenchTalk.tsx` hands it these) and the camera read one set of numbers.
import type { Inset, View } from '../model/camera';

/** The voice bar's resting height and its gap above the canvas's foot, in px. Typing a long message grows the bar. */
export const VOICE_BAR = { h: 52, gap: 14 };
/** The toolbar's strip, which her lines treat as taken. */
export const TOOLBAR_H = 48;
/** The band along the foot that the voice bar sits in, which her lines treat as taken. */
export const TALK_H = VOICE_BAR.gap + VOICE_BAR.h;

/** What the camera keeps clear: the toolbar's strip along the top (12 px down, a 30 px row, a margin under it), the
 *  voice bar and a margin along the foot, and a margin on the other sides. */
export const CANVAS_INSET: Inset = { top: 58, right: 24, bottom: TALK_H + 12, left: 24 };

/** The bench's interruption slot (`BenchView.tsx` lays it out): a card over the canvas's foot-right, above the shelf's
 *  button, as wide as `w` unless the viewport is narrower, and `head` tall plus a 16:9 picture. */
export const INTERRUPT = { w: 360, right: 12, bottom: 64, head: 40, gap: 12 };

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** The slot's rect in viewport px. */
export function slotRect(view: View): Rect {
  const w = Math.min(INTERRUPT.w, view.w - 2 * INTERRUPT.right);
  const h = INTERRUPT.head + (w * 9) / 16;
  return { x: view.w - INTERRUPT.right - w, y: view.h - INTERRUPT.bottom - h, w, h };
}

/** `CANVAS_INSET`, and while the slot holds a card also the column along the right that the card is in. */
export function insetFor(open: boolean, view: View): Inset {
  if (!open) return CANVAS_INSET;
  return { ...CANVAS_INSET, right: Math.max(CANVAS_INSET.right, view.w - slotRect(view).x + INTERRUPT.gap) };
}
