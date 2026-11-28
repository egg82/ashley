// What the rail's Today block says, from the glance's calendar: pure, so it is tested without a page. A calendar that
// could not be read is unknown, never "nothing on".
import type { HouseGlance } from '../../../api/types';

export type TodayView =
  | { state: 'reading' }
  | { state: 'not_connected' }
  | { state: 'unknown' }
  | { state: 'clear' }
  | { state: 'events'; events: { key: string; at: string; title: string }[] };

export function todayView(glance: HouseGlance | null | undefined): TodayView {
  if (glance === undefined) return { state: 'reading' };
  if (glance === null) return { state: 'unknown' };
  if (!glance.calendar_connected) return { state: 'not_connected' };
  if (glance.calendar === null) return { state: 'unknown' };
  const events = glance.calendar
    .filter((e) => e.day === 'today')
    .map((e, i) => ({ key: `${i}`, at: e.time ?? 'All day', title: e.title }));
  return events.length ? { state: 'events', events } : { state: 'clear' };
}
