// The offer to follow her while the page stayed (`moves.ts`): under her mark in the top bar, where its away state shows.
import { useEffect, useState } from 'preact/hooks';
import { NAV } from '../rooms';
import { followHer, stayHere, elsewhere, type Elsewhere } from './moves';

function said(to: Elsewhere): string {
  if (to.kind === 'working') return to.title ? `Ashley is working on “${to.title}”` : 'Ashley is working on a bench';
  return `Ashley went ${wentTo(to)}`;
}

function wentTo(to: Elsewhere): string {
  if (to.room === 'her') return 'back to chat';
  if (to.path !== NAV.find((r) => r.id === to.room)!.path) return 'to a bench';
  return `to ${NAV.find((r) => r.id === to.room)!.label}`;
}

function placeUnderMark(): Record<string, string> {
  const at = document.querySelector('.mark-menu')?.getBoundingClientRect();
  if (!at) return { top: '60px', left: '12px' };
  return { left: `${Math.max(12, at.left)}px`, top: `${at.bottom + 10}px` };
}

export function FollowHer() {
  const to = elsewhere.value;
  const [, resized] = useState(0);
  useEffect(() => {
    const again = () => resized((n) => n + 1);
    addEventListener('resize', again);
    return () => removeEventListener('resize', again);
  }, []);
  if (!to) return null;
  return (
    <div class="follow-her" role="status" style={placeUnderMark()}>
      <span>{said(to)}</span>
      <button class="btn sm primary" type="button" onClick={followHer}>Follow</button>
      <button class="btn sm ghost" type="button" onClick={stayHere}>Stay</button>
    </div>
  );
}
