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

/** The bench's interruption slot (`BenchView.tsx` lays it out): a card `w` wide with a `head` and a 16:9 picture. On a
 *  canvas at least `PHONE_W` wide it is over the foot-right, above the shelf's button; on a narrower one (a phone) it is
 *  at the top, under the toolbar's strip and as wide as the canvas less its gutters, so the voice bar and the shelf's
 *  button stay clear. */
export const INTERRUPT = { w: 360, right: 12, bottom: 64, head: 40, gap: 12 };
export const PHONE_W = 600;

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

const onPhone = (view: View): boolean => view.w < PHONE_W;
const heightOf = (w: number): number => INTERRUPT.head + (w * 9) / 16;

/** The slot's rect in viewport px. */
export function slotRect(view: View): Rect {
  if (onPhone(view)) {
    const w = view.w - 2 * INTERRUPT.right;
    return { x: INTERRUPT.right, y: CANVAS_INSET.top, w, h: heightOf(w) };
  }
  const w = Math.min(INTERRUPT.w, view.w - 2 * INTERRUPT.right);
  const h = heightOf(w);
  return { x: view.w - INTERRUPT.right - w, y: view.h - INTERRUPT.bottom - h, w, h };
}

/** The slot's CSS placement in a canvas `width` wide: `slotRect`'s, anchored the way the card's height can vary. */
export function slotStyle(width: number): Record<string, string> {
  if (onPhone({ w: width, h: 0 })) return { left: `${INTERRUPT.right}px`, right: `${INTERRUPT.right}px`, top: `${CANVAS_INSET.top}px`, bottom: 'auto', width: 'auto' };
  return { left: 'auto', top: 'auto', right: `${INTERRUPT.right}px`, bottom: `${INTERRUPT.bottom}px`, width: `min(${INTERRUPT.w}px, calc(100% - ${2 * INTERRUPT.right}px))` };
}

/** `CANVAS_INSET`, and while the slot holds a card also the band the card is in: the column along the right, or on a
 *  phone the band along the top. */
export function insetFor(open: boolean, view: View): Inset {
  if (!open) return CANVAS_INSET;
  const s = slotRect(view);
  if (onPhone(view)) return { ...CANVAS_INSET, top: s.y + s.h + INTERRUPT.gap };
  return { ...CANVAS_INSET, right: Math.max(CANVAS_INSET.right, view.w - s.x + INTERRUPT.gap) };
}
