// What the page draws over the canvas's edges, which the camera keeps clear when it frames something. Pure, so the
// voice bar's CSS (`BenchTalk.tsx` hands it these) and the camera read one set of numbers.
import type { Inset } from '../model/camera';

/** The voice bar's resting height and its gap above the canvas's foot, in px. Typing a long message grows the bar. */
export const VOICE_BAR = { h: 52, gap: 14 };
/** The toolbar's strip, which her lines treat as taken. */
export const TOOLBAR_H = 48;
/** The band along the foot that the voice bar sits in, which her lines treat as taken. */
export const TALK_H = VOICE_BAR.gap + VOICE_BAR.h;

/** What the camera keeps clear: the toolbar's strip along the top (12 px down, a 30 px row, a margin under it), the
 *  voice bar and a margin along the foot, and a margin on the other sides. */
export const CANVAS_INSET: Inset = { top: 58, right: 24, bottom: TALK_H + 12, left: 24 };
