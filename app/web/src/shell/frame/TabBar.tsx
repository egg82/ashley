// The phone's bottom tab bar, as the design draws it: Home, Chats, Find, House, Board, each a page.
import { useLocation } from 'preact-iso';
import { Icon, type IconName } from './Icon';

const TABS: readonly { path: string; label: string; icon: IconName }[] = [
  { path: '/', label: 'Home', icon: 'home' },
  { path: '/chat', label: 'Chats', icon: 'chat' },
  { path: '/find', label: 'Find', icon: 'find' },
  { path: '/house', label: 'House', icon: 'house' },
  { path: '/board', label: 'Board', icon: 'board' },
];

export function TabBar() {
  const { path } = useLocation();
  return (
    <nav class="tabbar" aria-label="Tabs">
      {TABS.map((t) => (
        <a key={t.path} class="tab" href={t.path} aria-current={path === t.path ? 'page' : undefined}><Icon name={t.icon} />{t.label}</a>
      ))}
    </nav>
  );
}
