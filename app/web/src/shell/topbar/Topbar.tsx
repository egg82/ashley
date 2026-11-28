// The top bar: her mark as the menu's button, where the page sits, the "N waiting" pill on the Desk, and the bearing nav
// and minimap, which stay until the menu has been checked against them.
import { useLocation } from 'preact-iso';
import type { Person } from '../../api/types';
import { benches } from '../../rooms/workshop/model/benches';
import { detail } from '../../rooms/workshop/model/bench';
import { benchOf, crumbFor, type RoomId } from '../rooms';
import { BearingNav } from './BearingNav';
import { Crumb } from './Crumb';
import { MarkMenu } from './MarkMenu';
import { Minimap } from './Minimap';
import { WaitingPill } from './WaitingPill';

function benchTitles(): Map<number, string> {
  const titles = new Map(benches.value.map((b) => [b.id, b.title]));
  const open = detail.value?.bench;
  if (open) titles.set(open.id, open.title);
  return titles;
}

export function Topbar({ current, person }: { current: RoomId; person: Person }) {
  const { path } = useLocation();
  return (
    <header class="topbar">
      <MarkMenu person={person} path={path} bench={benchOf(path) !== null} />
      <Crumb trail={crumbFor(path, benchTitles())} />
      <BearingNav current={current} />
      <div class="spacer" />
      {path === '/' && <WaitingPill />}
      <Minimap />
    </header>
  );
}
