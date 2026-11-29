// What the camera does when the bench's interruption slot fills: if the focused piece would sit under the card it
// glides clear once, and glides back when the card goes unless the person moved the camera meanwhile. Pure.
import type { Cam, View } from '../model/camera';
import type { Box } from '../model/mindmap';
import { CANVAS_INSET, INTERRUPT, PHONE_W, slotRect, TOOLBAR_H, type Rect } from './inset.ts';

export interface Glide {
  from: Cam;
  to: Cam;
}

const drawn = (cam: Cam, view: View, b: Box): Rect => ({
  x: (b.x - cam.x) * cam.z + view.w / 2,
  y: (b.y - cam.y) * cam.z + view.h / 2,
  w: b.w * cam.z,
  h: b.h * cam.z,
});

/** The camera that moves `box` (the focused piece's drawn rect) clear of the slot by the shorter of left or up that
 *  keeps it on screen (on a phone, where the slot is along the top, down), or null when it is already clear or neither way keeps it on screen. */
export function clearOfSlot(cam: Cam, view: View, box: Box): Cam | null {
  const p = drawn(cam, view, box);
  const s = slotRect(view);
  if (p.x >= s.x + s.w || p.x + p.w <= s.x || p.y >= s.y + s.h || p.y + p.h <= s.y) return null;
  if (view.w < PHONE_W) {
    const down = s.y + s.h + INTERRUPT.gap - p.y;
    return p.y + p.h + down <= view.h - CANVAS_INSET.bottom ? { ...cam, y: cam.y - down / cam.z } : null;
  }
  const left = p.x + p.w - s.x + INTERRUPT.gap;
  const up = p.y + p.h - s.y + INTERRUPT.gap;
  const ways = [
    { by: left, to: { ...cam, x: cam.x + left / cam.z }, ok: p.x - left >= 0 },
    { by: up, to: { ...cam, y: cam.y + up / cam.z }, ok: p.y - up >= TOOLBAR_H },
  ].filter((w) => w.ok);
  return ways.sort((a, b) => a.by - b.by)[0]?.to ?? null;
}

const SAME = 0.5;

/** Where the camera goes back to when the card goes: the glide's start if the camera is still where it ended. */
export function glideBack(cam: Cam, glide: Glide | null): Cam | null {
  if (!glide) return null;
  const { to } = glide;
  const still = Math.abs(cam.x - to.x) * cam.z < SAME && Math.abs(cam.y - to.y) * cam.z < SAME && Math.abs(cam.z - to.z) < 1e-6;
  return still ? glide.from : null;
}
