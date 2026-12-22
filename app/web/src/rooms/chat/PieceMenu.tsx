// The ⋯ on a result's header: Edit as a new version (for a piece whose text a person types) and a way to the piece on its bench.
import { useEffect, useRef } from 'preact/hooks';

export function PieceMenu({ bench, edit }: { bench: number; edit: (() => void) | null }) {
  const menu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const shut = () => { if (menu.current) menu.current.open = false; };
    const away = (e: Event) => menu.current?.open && !(e.target instanceof Node && menu.current.contains(e.target)) && shut();
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && menu.current?.open && (shut(), menu.current.querySelector('summary')?.focus());
    document.addEventListener('pointerdown', away);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerdown', away);
      document.removeEventListener('keydown', esc);
    };
  }, []);
  return (
    <details class="chat-menu piece-menu" ref={menu}>
      <summary class="btn sm ghost" aria-label="More for this result" title="More for this result">⋯</summary>
      <div class="chat-pop">
        {edit && <button class="btn sm ghost" type="button" onClick={() => { edit(); if (menu.current) menu.current.open = false; }}>Edit as a new version</button>}
        <a class="btn sm ghost" href={`/workshop/${bench}`}>On the bench</a>
      </div>
    </details>
  );
}
