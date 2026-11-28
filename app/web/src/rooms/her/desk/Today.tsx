// The rail's Today block: the day's calendar from the household's glance. Unknown renders as unknown.
import { houseGlance } from '../../../session/house';
import { todayView } from './todayView';

export function Today() {
  const view = todayView(houseGlance.value);
  return (
    <section class="today" aria-label="Today">
      <h2 class="label">Today</h2>
      {view.state === 'reading' && <span class="meta">Reading…</span>}
      {view.state === 'not_connected' && <span class="meta">No calendar connected</span>}
      {view.state === 'unknown' && <span class="unk">couldn't read</span>}
      {view.state === 'clear' && <span class="meta">Nothing today</span>}
      {view.state === 'events' && (
        <ul class="today-list">
          {view.events.map((e) => <li key={e.key}><span class="today-at">{e.at}</span> {e.title}</li>)}
        </ul>
      )}
    </section>
  );
}
