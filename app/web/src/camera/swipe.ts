/** How far a card is dragged sideways, in pixels, before letting go sends it away. */
export const SWIPE_PX = 96;

/** How far a card at the top of a phone is dragged up, in pixels, before letting go puts it away. */
export const FLICK_UP_PX = 64;

/** Whether a drag of `dy` pixels (negative is up) is a flick up. */
export function flicked(dy: number): boolean {
  return dy <= -FLICK_UP_PX;
}

/** Whether a drag of `dx` pixels is a swipe away. */
export function swiped(dx: number): boolean {
  return Math.abs(dx) >= SWIPE_PX;
}
