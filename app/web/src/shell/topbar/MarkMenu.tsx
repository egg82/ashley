// Her mark as the menu's button: a native disclosure, so keyboard and screen reader get it as the platform gives it.
// A still copy of her mark always shows, so the button is findable while her live body is docked elsewhere. On the Desk the
// summary also holds her body's home dock, drawn over the copy; on a bench her body is in the voice bar.
import { useEffect, useRef } from 'preact/hooks';
import type { Person } from '../../api/types';
import { AshleyMark } from '../../components/AshleyMark';
import { MenuPanel } from './MenuPanel';

export function MarkMenu({ person, path, bench }: { person: Person; path: string; bench: boolean }) {
  const menu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const outside = (e: Event) => {
      if (menu.current?.open && !menu.current.contains(e.target as Node)) menu.current.open = false;
    };
    document.addEventListener('pointerdown', outside);
    return () => document.removeEventListener('pointerdown', outside);
  }, []);
  const escape = (e: KeyboardEvent) => {
    if (e.key !== 'Escape' || !menu.current?.open) return;
    menu.current.open = false;
    menu.current.querySelector('summary')?.focus();
  };
  // A room link leaves the page; close the menu behind it.
  const followed = (e: Event) => {
    if (menu.current && (e.target as Element).closest('a')) menu.current.open = false;
  };
  return (
    <details class="mark-menu" ref={menu} onKeyDown={escape} onClick={followed}>
      <summary aria-label="Ashley, menu">
        <span class="mark-still"><AshleyMark size={bench ? 28 : 34} /></span>
        {!bench && <span class="mark-dock" data-dock-home />}
      </summary>
      <MenuPanel person={person} path={path} />
    </details>
  );
}
