// What her mark opens: You, then the rooms `menuFor` lists (Desk, Set up), then This screen.
import type { Person } from '../../api/types';
import { menuFor, type MenuEntry } from '../rooms';
import { ThisScreenRows } from './ThisScreenRows';
import { YouRows } from './YouRows';

const GROUPS: readonly { group: MenuEntry['group']; name: string }[] = [
  { group: 'desk', name: 'Desk' },
  { group: 'setup', name: 'Set up' },
];

export function MenuPanel({ person, path }: { person: Person; path: string }) {
  const entries = menuFor(person.admin === true);
  return (
    <div class="panel menu-panel">
      <YouRows person={person} />
      {GROUPS.map(({ group, name }) => (
        <section key={group} class="menu-group" aria-labelledby={`menu-${group}`}>
          <h2 class="label" id={`menu-${group}`}>{name}</h2>
          <ul>
            {entries.filter((e) => e.group === group).map((e) => (
              <li key={e.path}><a href={e.path} aria-current={e.path === path ? 'page' : undefined}>{e.label}</a></li>
            ))}
          </ul>
        </section>
      ))}
      <ThisScreenRows />
    </div>
  );
}
