// What Arrange draws: the head's button, the handle laid over each piece (pick it up or drag it, put another down on it,
// pin or unpin it) and the note when a change did not happen. The handle covers the piece, so nothing under it is
// pressed while arranging.
import type { KioskPiece } from '../api/types';
import type { LayoutKind } from '../components/parts/kinds';
import { arranging, enter, leave, moveOnto, note, picked, saving, togglePin, touched } from './arrange';
import { grab, wasDrag } from './drag';

const NAMES: Record<LayoutKind, string> = {
  clock: 'Clock', home: "Who's home", conversation: 'Conversation', controls: 'Controls', attention: 'Needs attention',
  printer: 'Printer', agenda: 'Today and tomorrow', weather: 'Weather',
};

export const pinnedWords = (p: KioskPiece) => (p.pinned_here ? 'pinned here' : 'pinned');

export function ArrangeButton() {
  const on = arranging.value;
  return (
    <button class={`btn k-arrange${on ? ' primary' : ''}`} type="button" onClick={on ? leave : enter}>
      {on ? 'Done' : 'Arrange'}
    </button>
  );
}

export function Handle({ piece }: { piece: KioskPiece }) {
  const name = NAMES[piece.kind as LayoutKind];
  const from = picked.value;
  const mine = from === piece.id;
  const tap = () => {
    if (wasDrag()) return;
    touched();
    if (from === null) picked.value = piece.id;
    else if (mine) picked.value = null;
    else void moveOnto(from, piece.id);
  };
  const label = from === null ? `Move ${name}` : mine ? `Put ${name} down` : `Move here, to ${name}'s place`;
  return (
    <div class={`k-handle${mine ? ' picked' : from === null ? '' : ' target'}`}>
      <button class="k-grab" type="button" aria-label={label} aria-pressed={mine} disabled={saving.value}
        onPointerDown={(e) => { touched(); grab(e, piece.id); }} onClick={tap}>
        <span class="k-grab-name">{name}</span>
        <span class="k-grab-hint">{from === null ? 'drag, or tap to move' : mine ? 'tap where it goes' : 'move here'}</span>
      </button>
      <button class="btn k-pin" type="button" disabled={saving.value} aria-label={`${piece.pinned ? 'Unpin' : 'Pin'} ${name}`}
        onClick={() => { touched(); void togglePin(piece.id); }}>
        {piece.pinned ? 'Unpin' : 'Pin'}
      </button>
    </div>
  );
}

export function ArrangeNote() {
  return <p class="k-arrange-note" role="status">{note.value}</p>;
}
