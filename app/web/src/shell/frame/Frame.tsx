// The frame every signed-in page draws inside: the sidebar, the main area (top bar, Follow and Stay bar, the page), and the
// Saved panel's slot.
import type { ComponentChildren } from 'preact';
import type { Person } from '../../api/types';
import { FollowHer } from '../her/FollowHer';
import { SavedPanel } from './SavedPanel';
import { useDrawer } from './drawer';
import { Sidebar } from './Sidebar';
import { TabBar } from './TabBar';
import { TopBar } from './TopBar';

export function Frame({ person, children }: { person: Person; children: ComponentChildren }) {
  const drawer = useDrawer();
  return (
    <div class="frame">
      <Sidebar person={person} open={drawer.open} />
      {drawer.open && <div class="shade" aria-hidden="true" onClick={drawer.hide} />}
      <main class="frame-main">
        <TopBar drawer={drawer.open} onMenu={drawer.toggle} />
        <FollowHer />
        {children}
      </main>
      <SavedPanel />
      <TabBar drawer={drawer.open} onChats={drawer.toggle} />
    </div>
  );
}
