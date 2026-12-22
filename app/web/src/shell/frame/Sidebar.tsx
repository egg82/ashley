// The left sidebar, as the design draws it: her mark and name, the pages, the person's open projects (benches), the room
// screens, and the person at the foot with Settings.
import { useLocation } from 'preact-iso';
import { useEffect } from 'preact/hooks';
import type { Person } from '../../api/types';
import { benches, loadBenches } from '../../rooms/workshop/model/benches';
import { onBenchChanged, onResync } from '../../session/live';
import { PHONE, useMedia } from '../../components/useMedia';
import { watchChats } from '../../rooms/chat/chats';
import { benchOf } from '../rooms';
import { RecentChats } from './RecentChats';
import { Icon, type IconName } from './Icon';

const PAGES: readonly { path: string; label: string; icon: IconName }[] = [
  { path: '/', label: 'Home', icon: 'home' },
  { path: '/find', label: 'Find', icon: 'find' },
  { path: '/board', label: 'Her board', icon: 'board' },
  { path: '/house', label: 'The house', icon: 'house' },
];

function here(path: string, to: string): 'page' | undefined {
  return path === to ? 'page' : undefined;
}

function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join('');
}

/** The open benches as last read, kept current while the sidebar shows. */
function useBenches(): void {
  useEffect(() => {
    void loadBenches();
    const off = [onBenchChanged(() => void loadBenches()), onResync(() => void loadBenches())];
    const chats = watchChats();
    return () => {
      off.forEach((o) => o());
      chats();
    };
  }, []);
}

export function Sidebar({ person, open: drawer }: { person: Person; open: boolean }) {
  const { path } = useLocation();
  useBenches();
  const open = benchOf(path);
  // On a phone the drawer is the Chats tab: the chats come first.
  const phone = useMedia(PHONE);
  return (
    <aside class={drawer ? 'sidebar open' : 'sidebar'} id="sidebar" aria-label="Navigation">
      <header class="sb-head">
        <a class="sb-brand" href="/">
          <svg class="sb-mark" viewBox="0 0 36 36" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M3 16v4m6-9v14M15 5v26m6-22v18m6-14v10m6-7v4" /></svg>
          Ashley
        </a>
      </header>
      <nav class="sb-nav" aria-label="Pages">
        {phone && <RecentChats />}
        {PAGES.map((p) => <a key={p.path} class="sb-item" href={p.path} aria-current={here(path, p.path)}><Icon name={p.icon} />{p.label}</a>)}
        <h2 class="sb-title"><a href="/workshop" aria-current={here(path, '/workshop')}>Projects</a></h2>
        <ul class="sb-list">
          {benches.value.map((b) => (
            <li key={b.id}><a class="sb-item sb-bench" href={`/workshop/${b.id}`} aria-current={open === b.id ? 'page' : undefined}><Icon name="folder" /><span>{b.title}</span></a></li>
          ))}
        </ul>
        {!phone && <RecentChats />}
        <h2 class="sb-title">Room screens</h2>
        <a class="sb-item sb-room" href="/kiosk" target="_blank" rel="noopener"><Icon name="screen" />Open a room screen</a>
      </nav>
      <footer class="sb-foot">
        <a class="sb-who" href="/you" aria-current={here(path, '/you')}><span class="sb-avatar" aria-hidden="true">{initials(person.name)}</span>{person.name}</a>
        <a class="sb-gear" href="/settings/household" aria-label="Settings" aria-current={path.startsWith('/settings') ? 'page' : undefined}><Icon name="settings" /></a>
      </footer>
    </aside>
  );
}
