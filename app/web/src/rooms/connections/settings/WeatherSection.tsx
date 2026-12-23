// "Weather on screens": one switch per weather entity, at most one on: the one whose weather the screens show.
import type { House } from './house';
import { weatherLines } from './house';
import { idsOf, withIds } from './draft';
import { Row } from './Row';
import { draft, edit } from './state';
import { Switch } from './Switch';

const KEY = 'weather_entities';

export function WeatherSection({ house }: { house: House }) {
  const lines = weatherLines(house, idsOf(draft.value, KEY));
  return (
    <section class="panel cn-set">
      <div class="cn-set-head"><h2>Weather on screens</h2></div>
      <p class="cn-blurb">Whose weather the hallway tablet, Home and the house page show: the temperature now and any rain coming. Pick one. With none picked there is no weather line.</p>
      {lines.length === 0
        ? <p class="set-empty">The house has no weather.</p>
        : (
          <ul class="set-rows">
            {lines.map((l) => (
              <Row key={l.id} name={l.name} sub={l.sub} note={l.missing ? 'Not in Home Assistant right now' : null}>
                <Switch label="Show this weather" checked={l.only}
                  onChange={() => edit(withIds(draft.value, KEY, '', l.only ? [] : [l.id]))} />
              </Row>
            ))}
          </ul>
        )}
    </section>
  );
}
