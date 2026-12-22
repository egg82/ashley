// The frame every signed-in page draws inside: the sidebar, the main area (top bar, Follow and Stay bar, the page), and the
// Saved panel's slot.
import type { ComponentChildren } from 'preact';
import type { Person } from '../../api/types';
import { FollowHer } from '../her/FollowHer';
import { SavedPanel } from './SavedPanel';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';

export function Frame({ person, children }: { person: Person; children: ComponentChildren }) {
  return (
    <div class="frame">
      <Sidebar person={person} />
      <main class="frame-main">
        <TopBar />
        <FollowHer />
        {children}
      </main>
      <SavedPanel />
    </div>
  );
}
