// The Follow and Stay bar under the top bar while the page stayed (`moves.ts`): she moved the page, or is working at a bench.
import { NAV } from '../rooms';
import { followHer, stayHere, elsewhere, type Elsewhere } from './moves';

export function said(to: Elsewhere): string {
  if (to.kind === 'working') return to.title ? `Ashley is working on “${to.title}”` : 'Ashley is working on a project';
  return `Ashley went ${wentTo(to)}`;
}

function wentTo(to: Elsewhere): string {
  if (to.room === 'her') return 'back to chat';
  if (to.path !== NAV.find((r) => r.id === to.room)!.path) return 'to a project';
  return `to ${NAV.find((r) => r.id === to.room)!.label}`;
}

export function FollowHer() {
  const to = elsewhere.value;
  if (!to) return null;
  return (
    <div class="herbar" role="status">
      <span class="dot" aria-hidden="true" />
      <span class="grow">{said(to)}</span>
      <button class="btn sm" type="button" onClick={followHer}>Follow</button>
      <button class="btn sm ghost" type="button" onClick={stayHere}>Stay</button>
    </div>
  );
}
