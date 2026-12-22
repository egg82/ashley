// The ⋯ menu beside a page's title. A press outside it or Esc shuts it; `children` gets `shut` for an item that should.
import type { ComponentChildren } from 'preact';
import { useEffect, useRef } from 'preact/hooks';

export function MoreMenu({ label, children }: { label: string; children: (shut: () => void) => ComponentChildren }) {
  const menu = useRef<HTMLDetailsElement>(null);
  const shut = () => { if (menu.current) menu.current.open = false; };
  useEffect(() => {
    const away = (e: Event) => {
      const el = menu.current;
      if (el?.open && !(e.target instanceof Node && el.contains(e.target))) el.open = false;
    };
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && shut();
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', esc);
    };
  }, []);
  return (
    <details class="chat-menu" ref={menu}>
      <summary class="btn sm ghost" aria-label={label} title={label}>⋯</summary>
      <div class="chat-pop">{children(shut)}</div>
    </details>
  );
}
