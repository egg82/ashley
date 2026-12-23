// "A list on the hallway screen": one switch per to-do list, at most one on: the one whose open items the tablet shows.
import type { House } from './house';
import { listLines } from './house';
import { idsOf, withIds } from './draft';
import { Row } from './Row';
import { draft, edit } from './state';
import { Switch } from './Switch';

const KEY = 'glance_lists';

export function ScreenListSection({ house }: { house: House }) {
  const lines = listLines(house, idsOf(draft.value, KEY));
  return (
    <section class="panel cn-set">
      <div class="cn-set-head"><h2>A list on the hallway screen</h2></div>
      <p class="cn-blurb">The list whose open items the tablet shows, such as the shopping. Anyone who stands in the hallway can read it, so pick one the household shares. Pick one. With none picked the tablet shows no list.</p>
      {lines.length === 0
        ? <p class="set-empty">The house has no to-do lists.</p>
        : (
          <ul class="set-rows">
            {lines.map((l) => (
              <Row key={l.id} name={l.name} sub={l.sub} note={l.missing ? 'Not in Home Assistant right now' : null}>
                <Switch label="Show on the hallway screen" checked={l.only}
                  onChange={() => edit(withIds(draft.value, KEY, '', l.only ? [] : [l.id]))} />
              </Row>
            ))}
          </ul>
        )}
    </section>
  );
}
