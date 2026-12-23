// What the agenda part says, from today's and tomorrow's events: pure, so it is tested without a page. A calendar that
// could not be read, one that is not connected and a quiet two days are three different things.
import { hour, locale } from '../../household/format.ts';
import type { KioskEvent } from '../../api/types';

/** The household's calendar as a route gave it: `events` is null when the calendars could not be read now. */
export interface AgendaRead {
  connected: boolean;
  events: readonly KioskEvent[] | null;
}

export type AgendaView =
  | { state: 'reading' }
  | { state: 'unknown' }
  | { state: 'not_connected' }
  | { state: 'clear' }
  | { state: 'events'; rows: { key: string; title: string; when: string }[] };

/** An event's time in the household's locale and clock; "All day" for an all-day one. `time` is the household's own wall
 * clock (`HH:MM`), so it is formatted as a plain time of day and never moved to this screen's zone. */
export function whenOf(time: string | null, wording: string = locale()): string {
  if (time === null) return 'All day';
  const [h = 0, m = 0] = time.split(':').map(Number);
  return new Date(Date.UTC(2000, 0, 1, h, m)).toLocaleTimeString(wording, { hour: hour(), minute: '2-digit', timeZone: 'UTC' });
}

/** An event under way that ends today says until when; `whenOf` words the rest. A server older than this page sends no
 * `until_time` at all. */
function spanOf(e: Omit<KioskEvent, 'until_time'> & Partial<KioskEvent>): string {
  return e.until_time ? `Until ${whenOf(e.until_time)}` : whenOf(e.time);
}

const DAYS = [['today', 'Today'], ['tomorrow', 'Tomorrow']] as const;

/** `read` is undefined before the calendars are read and null when the read failed. Today's rows come first, each day's
 * in the order given. */
export function agendaView(read: AgendaRead | null | undefined): AgendaView {
  if (read === undefined) return { state: 'reading' };
  if (read === null) return { state: 'unknown' };
  if (!read.connected) return { state: 'not_connected' };
  if (read.events === null) return { state: 'unknown' };
  const events = read.events;
  const rows = DAYS.flatMap(([day, name]) => events.filter((e) => e.day === day).map((e, i) => (
    { key: `${day}-${i}-${e.title}`, title: e.title, when: `${name} · ${spanOf(e)}` }
  )));
  return rows.length ? { state: 'events', rows } : { state: 'clear' };
}
