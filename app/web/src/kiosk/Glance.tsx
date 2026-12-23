// The glance of the fixed page: the weather, today's and tomorrow's events, the picked list once there is one, and that
// reminders have no source yet.
import { AgendaList } from '../components/parts/Agenda';
import { SharedList } from '../components/parts/SharedList';
import { WeatherLine } from '../components/parts/Weather';
import { kioskAgenda, kioskList, kioskWeather } from './sources';
import { glance } from './state';

export function Glance() {
  const reminders = glance.value?.not_connected.includes('reminders') ?? true;
  const listed = kioskList.list.value;
  return (
    <section class="k-glance" aria-label="Today and tomorrow">
      <WeatherLine read={kioskWeather.weather.value} named />
      <h2 class="label">Today and tomorrow</h2>
      <AgendaList read={kioskAgenda.agenda.value} />
      {(listed?.state === 'shown' || listed?.state === 'unknown') && <SharedList read={listed} />}
      {reminders && <p class="meta k-source">Reminders · <span class="unk">not connected</span></p>}
    </section>
  );
}
