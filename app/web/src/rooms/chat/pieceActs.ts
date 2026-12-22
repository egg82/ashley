// A change to a result, sent as a bench command from the chat or the project page, and the toast that says what it did.
import { signal } from '@preact/signals';
import { ApiError, applyCommand } from '../../api/client';
import { undoTurn } from '../../api/turnUndo';
import type { CommandRequest } from '../../api/types';
import { unreachable } from '../workshop/model/benches';
import { whyNot } from '../workshop/pieces/why';
import { undoOf } from './offers';
import { refusedSays } from './undoTurn';

export interface Toast {
  text: string;
  /** Takes the change back; null when there is nothing to take back. */
  undo: (() => void) | null;
}

export const toast = signal<Toast | null>(null);

const SHOWN_MS = 10000;
let timer: ReturnType<typeof setTimeout> | undefined;

export function dismiss(): void {
  clearTimeout(timer);
  toast.value = null;
}

function say(next: Toast): void {
  dismiss();
  toast.value = next;
  timer = setTimeout(dismiss, SHOWN_MS);
}

/** Sends `command` to bench `bench`, reads the page back with `reread`, and says `done` with an Undo, or why it didn't take. */
export async function act(bench: number, command: CommandRequest, done: string, reread: () => Promise<void>): Promise<void> {
  dismiss();
  try {
    const reply = await applyCommand(bench, command);
    await reread();
    if ('reason' in reply) return say({ text: whyNot(reply.reason), undo: null });
    const back = undoOf(command, reply);
    say({ text: done, undo: back && (() => void act(bench, back, 'Undone', reread)) });
  } catch (error) {
    say({ text: whyNot(unreachable(error) ? 'unreachable' : 'failed'), undo: null });
  }
}

/** Whether a turn is being taken back, so it is not asked for twice. */
export const takingBack = signal(false);

/** Undoes the whole turn that made command `seq` of bench `bench`, reads the page back with `reread`, and says what came of it. */
export async function takeBackTurn(bench: number, seq: number, reread: () => Promise<void>): Promise<void> {
  dismiss();
  takingBack.value = true;
  try {
    const reply = await undoTurn(bench, seq);
    await reread();
    say({ text: 'refused' in reply ? refusedSays(reply) : 'Turn undone', undo: null });
  } catch (error) {
    await reread();
    const closed = error instanceof ApiError && error.status === 410;
    say({ text: whyNot(closed ? 'closed' : unreachable(error) ? 'unreachable' : 'failed'), undo: null });
  } finally {
    takingBack.value = false;
  }
}
