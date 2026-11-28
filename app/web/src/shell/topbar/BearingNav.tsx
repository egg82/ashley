// The rooms by compass bearing from her. A bottom bar on phones. The room she went to while the page waited
// (`her/moves.ts`) holds her away dock.
import { elsewhere } from '../her/moves';
import { NAV, type RoomId } from '../rooms';

export function BearingNav({ current }: { current: RoomId }) {
  const away = elsewhere.value?.room;
  return (
    <nav class="bearing" aria-label="Rooms">
      {NAV.map((r) => (
        <a key={r.id} href={r.path} data-room={r.id} aria-current={r.id === current ? 'page' : undefined}
          class={r.id === away ? 'her-there' : undefined}>
          <span class="deg">{r.bearing}</span>
          <span class="lbl">{r.label}</span>
          {r.id === away && <span class="away-dock" data-dock-away />}
        </a>
      ))}
    </nav>
  );
}
