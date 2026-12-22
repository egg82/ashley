// The phone's bottom tab bar, as the design draws it: Home, Chats, Find, House, Board. Chats opens the drawer, where the
// chats and projects are (the chats themselves arrive with #431); the rest are pages.
import { useLocation } from 'preact-iso';
import { Icon, type IconName } from './Icon';

const TABS: readonly { path: string; label: string; icon: IconName }[] = [
  { path: '/', label: 'Home', icon: 'home' },
  { path: '/find', label: 'Find', icon: 'find' },
  { path: '/house', label: 'House', icon: 'house' },
  { path: '/board', label: 'Board', icon: 'board' },
];

export function TabBar({ drawer, onChats }: { drawer: boolean; onChats: () => void }) {
  const { path } = useLocation();
  const tab = (t: (typeof TABS)[number]) => (
    <a key={t.path} class="tab" href={t.path} aria-current={path === t.path ? 'page' : undefined}><Icon name={t.icon} />{t.label}</a>
  );
  return (
    <nav class="tabbar" aria-label="Tabs">
      {tab(TABS[0]!)}
      <button class="tab" type="button" aria-expanded={drawer} aria-controls="sidebar" onClick={onChats}><Icon name="chat" />Chats</button>
      {TABS.slice(1).map(tab)}
    </nav>
  );
}
