// The menu's You group: the signed-in person's card of what she knows about them.
import { useState } from 'preact/hooks';
import type { Person } from '../../api/types';
import { drawPart } from '../../components/parts/registry';
import { PERSON_SOURCES } from '../../session/parts';
import { YOU } from '../rooms';

export function YouRows({ person }: { person: Person }) {
  const [card, setCard] = useState(false);
  return (
    <section class="menu-group" aria-labelledby="menu-you">
      <h2 class="label" id="menu-you">You · {person.name}</h2>
      <button class="btn sm" type="button" aria-expanded={card} onClick={() => setCard(!card)}>What she knows about you</button>
      {card && drawPart('person', PERSON_SOURCES, String(person.id))}
      <ul>
        {YOU.map((e) => <li key={e.anchor}><a href={`${e.path}#${e.anchor}`}>{e.label}</a></li>)}
      </ul>
    </section>
  );
}
