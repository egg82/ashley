// When the kiosk's takeover hands the screen back: the feed's expiry (the camera has gone quiet; a further detection
// moves it later), then a delay held in `live.json` (`handback_s`). Times are in the one unit the caller uses.

/** The moment the takeover ends. */
export function handBackAt(expiresAt: number, delay: number): number {
  return expiresAt + delay;
}

/** Whether the takeover is still up at `now`. */
export function holds(now: number, expiresAt: number, delay: number): boolean {
  return now < handBackAt(expiresAt, delay);
}
