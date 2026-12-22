// The top bar: where the page sits, then her presence and what waits on the person.
import { useLocation } from 'preact-iso';
import { benches } from '../../rooms/workshop/model/benches';
import { detail } from '../../rooms/workshop/model/bench';
import { summary } from '../../rooms/chat/openChat';
import { crumbFor, NAV } from '../rooms';
import { Crumb } from './Crumb';
import { Icon } from './Icon';
import { Presence } from './Presence';
import { WaitingPill } from './WaitingPill';

function projectOfChat(): { id: number; title: string } | undefined {
  const at = summary.value?.bench_id;
  const found = at == null ? undefined : benches.value.find((b) => b.id === at);
  return found && { id: found.id, title: found.title };
}

function benchTitles(): Map<number, string> {
  const titles = new Map(benches.value.map((b) => [b.id, b.title]));
  const open = detail.value?.bench;
  if (open) titles.set(open.id, open.title);
  return titles;
}

export function TopBar({ drawer, onMenu }: { drawer: boolean; onMenu: () => void }) {
  const { path } = useLocation();
  return (
    <header class="topbar">
      <button class="menu-btn" type="button" aria-label="Menu" aria-expanded={drawer} aria-controls="sidebar" onClick={onMenu}><Icon name="menu" /></button>
      <Crumb trail={crumbFor(path, benchTitles(), NAV, summary.value?.title, projectOfChat())} />
      <div class="spacer" />
      <Presence />
      <WaitingPill />
    </header>
  );
}
