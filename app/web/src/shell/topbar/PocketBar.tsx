// The Pocket's foot bar: Find and House, each scrolling to that section of the Pocket's one list (`rooms/her/desk/Pocket.tsx`).
import { useMedia, PHONE } from '../../components/useMedia';
import { reduced } from '../motion';

const SECTIONS = [
  { name: 'Find', glyph: '⌕', at: '.pocket-find' },
  { name: 'House', glyph: '⌂', at: '.pocket-house' },
] as const;

export function showSection(at: string): void {
  document.querySelector(at)?.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' });
}

export function PocketBar() {
  if (!useMedia(PHONE)) return null;
  return (
    <nav class="pocket-bar" aria-label="Sections">
      {SECTIONS.map((s) => (
        <button key={s.name} class="btn ghost" type="button" onClick={() => showSection(s.at)}>
          <span aria-hidden="true">{s.glyph}</span>{s.name}
        </button>
      ))}
    </nav>
  );
}
