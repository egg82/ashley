// Arrange mode on a laid-out screen: which piece is picked, the moves and pins sent for it, and the return to the
// screen by itself once nothing has been touched for the layout's `arrange_idle_s`. The server decides every move; a
// piece it refuses, or that could not be sent, stays where it was and a note says so.
import { signal } from '@preact/signals';
import { ApiError } from '../api/client';
import { moveKioskPiece } from '../api/kioskArrange';
import { validLayout } from './layout';
import { layout, refresh } from './state';

export const arranging = signal(false);
/** The piece a tap picked up, waiting for the tap that says where it goes. */
export const picked = signal<number | null>(null);
export const saving = signal(false);
/** What just went wrong, shown for a moment; empty when nothing did. */
export const note = signal('');

const NOTE_MS = 6000;
let idle: ReturnType<typeof setTimeout> | undefined;
let fading: ReturnType<typeof setTimeout> | undefined;

export function say(text: string): void {
  note.value = text;
  clearTimeout(fading);
  fading = setTimeout(() => (note.value = ''), NOTE_MS);
}

export function leave(): void {
  clearTimeout(idle);
  arranging.value = false;
  picked.value = null;
}

/** Restarts the idle time; every touch or key while arranging calls it. */
export function touched(): void {
  clearTimeout(idle);
  const after = layout.value?.arrange_idle_s;
  if (arranging.value && after) idle = setTimeout(leave, after * 1000);
}

export function enter(): void {
  arranging.value = true;
  picked.value = null;
  note.value = '';
  touched();
}

function refusal(error: unknown, spotPinned: boolean): string {
  if (error instanceof ApiError && error.status === 429) return 'Too many changes at once. Wait a moment, then try again.';
  if (!(error instanceof ApiError) || error.status !== 409) return "Can't reach her, so it stayed where it was.";
  return spotPinned ? 'That spot is pinned. Unpin it first, then move there.' : "It couldn't go there, so it went back.";
}

/** Sends piece `id` to `order`, pinned or not. */
async function send(id: number, order: number, pinned: boolean): Promise<void> {
  const placed = layout.value?.placed ?? [];
  const piece = placed.find((p) => p.id === id);
  if (!piece || saving.value) return;
  const spotPinned = placed.some((p) => p.id !== id && p.order === order && p.pinned);
  saving.value = true;
  try {
    const got = validLayout(await moveKioskPiece({ piece_id: id, order, size: piece.size, pinned }));
    if (got) layout.value = got;
    note.value = '';
  } catch (error) {
    say(refusal(error, spotPinned));
    // A refusal means the screen is not as this page had it; a 401 that it is no longer paired.
    if (error instanceof ApiError && (error.status === 401 || error.status === 409)) await refresh('layout');
  } finally {
    saving.value = false;
  }
}

/** Puts piece `id` where piece `onto` is, and pins it there. */
export async function moveOnto(id: number, onto: number): Promise<void> {
  const target = layout.value?.placed.find((p) => p.id === onto);
  picked.value = null;
  if (target && id !== onto) await send(id, target.order, true);
}

export async function togglePin(id: number): Promise<void> {
  const piece = layout.value?.placed.find((p) => p.id === id);
  picked.value = null;
  if (piece) await send(id, piece.order, !piece.pinned);
}
