// The household's calendar: today's and tomorrow's events, title and time. `AgendaList` is pure, for a surface with its
// own heading; `Agenda` is the piece of a screen.
import { agendaView, type AgendaRead } from './agendaView';
import type { AgendaSource } from './sources';

export function AgendaList({ read }: { read: AgendaRead | null | undefined }) {
  const view = agendaView(read);
  if (view.state === 'reading') return <span class="meta">Reading…</span>;
  if (view.state === 'unknown') return <span class="unk">unknown</span>;
  if (view.state === 'not_connected') return <p class="meta k-source">Calendar · <span class="unk">not connected</span></p>;
  if (view.state === 'clear') return <span class="k-none">Nothing today or tomorrow</span>;
  return (
    <ul class="k-events">
      {view.rows.map((r) => (
        <li key={r.key}>
          <span class="k-what">{r.title}</span>
          <time class="meta k-when">{r.when}</time>
        </li>
      ))}
    </ul>
  );
}

export function Agenda({ source }: { source: AgendaSource }) {
  return (
    <section class="k-day" aria-label="Today and tomorrow">
      <h2 class="label">Today and tomorrow</h2>
      <AgendaList read={source.agenda.value} />
    </section>
  );
}
