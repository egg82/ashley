// The glance of the fixed page: the weather, today's and tomorrow's events, and that reminders have no source yet.
import { AgendaList } from '../components/parts/Agenda';
import { WeatherLine } from '../components/parts/Weather';
import { kioskAgenda, kioskWeather } from './sources';
import { glance } from './state';

export function Glance() {
  const reminders = glance.value?.not_connected.includes('reminders') ?? true;
  return (
    <section class="k-glance" aria-label="Today and tomorrow">
      <WeatherLine read={kioskWeather.weather.value} named />
      <h2 class="label">Today and tomorrow</h2>
      <AgendaList read={kioskAgenda.agenda.value} />
      {reminders && <p class="meta k-source">Reminders · <span class="unk">not connected</span></p>}
    </section>
  );
}
