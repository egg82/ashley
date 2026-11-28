// The offer to follow her while the page stayed (`moves.ts`): below the bearing her mark waits at in the top bar; on a
// phone, whose bearings are a bottom bar under the composer, at the top, clear of what the person is typing.
import { useEffect, useState } from 'preact/hooks';
import { NAV, type NavRoomId } from '../rooms';
import { followHer, stayHere, elsewhere, type Elsewhere } from './moves';

/** The room's bearing link as laid out now (the top bar, or the bottom bar on a phone). */
function bearingOf(id: NavRoomId): HTMLElement | null {
  return document.querySelector<HTMLElement>(`.bearing a[data-room="${id}"]`);
}

function said(to: Elsewhere): string {
  if (to.kind === 'working') return to.title ? `Ashley is working on “${to.title}”` : 'Ashley is working on a bench';
  return `Ashley went ${wentTo(to)}`;
}

function wentTo(to: Elsewhere): string {
  if (to.room === 'her') return 'back to chat';
  if (to.path !== NAV.find((r) => r.id === to.room)!.path) return 'to a bench';
  return `to ${NAV.find((r) => r.id === to.room)!.label}`;
}

function placeBy(to: Elsewhere): Record<string, string> {
  const at = bearingOf(to.room)?.getBoundingClientRect();
  if (!at || at.top > window.innerHeight / 2) return { top: '60px', left: '50%', transform: 'translateX(-50%)' };
  return { right: `${Math.max(8, Math.min(window.innerWidth - at.right, window.innerWidth - 300))}px`, top: `${at.bottom + 10}px` };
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
    <div class="follow-her" role="status" style={placeBy(to)}>
      <span>{said(to)}</span>
      <button class="btn sm primary" type="button" onClick={followHer}>Follow</button>
      <button class="btn sm ghost" type="button" onClick={stayHere}>Stay</button>
    </div>
  );
}
