// How a quiet-hours window reads on the page.
import type { QuietHours } from '../../api/types.ts';

/** The hour as a person reads it on `clock`: `22:00`, or `10 PM`. */
export function hourLabel(hour: number, clock: '12h' | '24h'): string {
  if (clock === '24h') return `${String(hour).padStart(2, '0')}:00`;
  return `${hour % 12 === 0 ? 12 : hour % 12} ${hour < 12 ? 'AM' : 'PM'}`;
}

/** Her sentence for a window, or for none. */
export function quietSentence(w: QuietHours['quiet'], clock: '12h' | '24h'): string {
  if (!w) return 'No quiet hours. I may speak up at any hour.';
  return `${hourLabel(w.start, clock).toLowerCase()} to ${hourLabel(w.end, clock).toLowerCase()}, I keep to myself. Answers still come.`;
}

/** An SVG arc along a 24-hour dial (midnight at the top, clockwise) from hour `start` to hour `end`, centred on `c`. */
export function dialArc(start: number, end: number, c: number, r: number): string {
  const at = (h: number) => {
    const a = (h / 24) * 2 * Math.PI;
    return `${+(c + r * Math.sin(a)).toFixed(2)} ${+(c - r * Math.cos(a)).toFixed(2)}`;
  };
  const span = (end - start + 24) % 24;
  return `M${at(start)} A${r} ${r} 0 ${span > 12 ? 1 : 0} 1 ${at(end)}`;
}
