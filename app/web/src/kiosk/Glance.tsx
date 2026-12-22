// The glance of the fixed page: today's and tomorrow's events, and the sources with nothing behind them yet. "Not
// connected" where no source exists; a source that cannot be read now is "unknown".
import { Agenda } from './Agenda';
import { glance } from './state';

const SOURCE = { calendar: 'Calendar', reminders: 'Reminders' };
const NOT_YET = ['calendar', 'reminders'] as const;

export function Glance() {
  const seen = glance.value;
  const missing = seen?.not_connected ?? NOT_YET;
  return (
    <section class="k-glance" aria-label="Today and tomorrow">
      <h2 class="label">Today and tomorrow</h2>
      {seen?.not_connected.includes('calendar') === false && <Agenda events={seen.calendar} />}
      {missing.map((s) => (
        <p key={s} class="meta k-source">{SOURCE[s]} · <span class="unk">not connected</span></p>
      ))}
    </section>
  );
}
