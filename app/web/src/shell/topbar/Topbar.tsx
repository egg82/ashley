// The top bar: her mark as the menu's button, where the page sits, and the "N waiting" pill on the Desk.
import { useLocation } from 'preact-iso';
import type { Person } from '../../api/types';
import { benches } from '../../rooms/workshop/model/benches';
import { detail } from '../../rooms/workshop/model/bench';
import { benchOf, crumbFor } from '../rooms';
import { Crumb } from './Crumb';
import { MarkMenu } from './MarkMenu';
import { WaitingPill } from './WaitingPill';

function benchTitles(): Map<number, string> {
  const titles = new Map(benches.value.map((b) => [b.id, b.title]));
  const open = detail.value?.bench;
  if (open) titles.set(open.id, open.title);
  return titles;
}

export function Topbar({ person }: { person: Person }) {
  const { path } = useLocation();
  return (
    <header class="topbar">
      <MarkMenu person={person} path={path} bench={benchOf(path) !== null} />
      <Crumb trail={crumbFor(path, benchTitles())} />
      <div class="spacer" />
      {path === '/' && <WaitingPill />}
    </header>
  );
}
