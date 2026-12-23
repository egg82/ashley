// The house at a glance, under the lanes: who is home, what needs the person, the weather and the calendar, from the shared parts.
// A household with no calendar or weather source is shown none.
import { drawPart } from '../../../components/parts/registry';
import { PERSON_SOURCES } from '../../../session/parts';

export function AtHome() {
  return (
    <section class="home-glance" aria-label="At home">
      <div class="home-lane-head">
        <h2>At home</h2>
        <a class="link" href="/house">Open house {'\u2192'}</a>
      </div>
      <div class="home-glance-grid">
        {drawPart('home', PERSON_SOURCES)}
        {drawPart('attention', PERSON_SOURCES)}
        {drawPart('weather', PERSON_SOURCES)}
        {PERSON_SOURCES.agenda.agenda.value?.connected !== false && drawPart('agenda', PERSON_SOURCES)}
      </div>
    </section>
  );
}
