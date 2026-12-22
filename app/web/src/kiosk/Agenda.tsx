// The glance's calendar: today's and tomorrow's events, title and time. Unknown renders as unknown, and a quiet day says so.
import { ofDay, whenOf, type AgendaEvent } from './agenda.ts';

const DAYS = [['today', 'Today'], ['tomorrow', 'Tomorrow']] as const;

/** `events` is null when the calendars could not be read now. */
export function Agenda({ events }: { events: readonly AgendaEvent[] | null | undefined }) {
  if (events == null) return <span class="unk">unknown</span>;
  if (!events.length) return <span class="k-none">Nothing today or tomorrow</span>;
  return (
    <ul class="k-agenda">
      {DAYS.flatMap(([day, name]) => ofDay(events, day).map((e, i) => (
        <li key={`${day}-${i}-${e.title}`}>
          <span class="k-what">{e.title}</span>
          <time class="meta k-when">{name} · {whenOf(e.time)}</time>
        </li>
      )))}
    </ul>
  );
}
