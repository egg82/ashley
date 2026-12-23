// What a board row offers, by the item's kind and state: pure, so it is tested without a page. A proposal is agreed to or
// declined by a tap while `can_tap`, else by answering her in the conversation it was made in; a live watch can be
// paused or cancelled and an on-hold one resumed or cancelled; an open errand is cancelled at its live check, a reminder still to fire can be cancelled, and one that fired
// and did not reach the person dismissed; a repeating one can be given a method (or lose it); something she did on her own can
// be undone only while the server offers it (`can_undo`), and a print she queued is offered as Cancel (`stop`), which takes
// it back the same way while nobody has started it.
import type { ActionUndone, UndoDone, WorkItem } from '../../../api/types';
import { SETUP_KINDS, setupKind } from '../../../shell/setup/needs.ts';

type UndoHow = ActionUndone['how'];

export type Offer =
  | { kind: 'answer'; proposal: number }
  | { kind: 'reply'; here: boolean }
  | { kind: 'pause'; watch: number }
  | { kind: 'resume'; watch: number }
  | { kind: 'cancel'; watch: number }
  | { kind: 'undo'; action: number }
  | { kind: 'stop'; action: number }
  | { kind: 'cancel_reminder'; reminder: number; fired: boolean }
  | { kind: 'method'; reminder: number; current: string | null }
  | { kind: 'open'; path: string; act: string };

/** Whether the item's Undo stops something still waiting to happen, which the board words as Cancel. */
function stops(item: WorkItem): boolean {
  return item.undo?.kind === 'print_cancel';
}

/** The actions row `item` offers; `open` is the conversation open on this screen, where a reply can be typed. */
export function offers(item: WorkItem, open: number | null): Offer[] {
  const setup = setupKind(item.kind);
  if (setup) return [{ kind: 'open', path: SETUP_KINDS[setup].path, act: SETUP_KINDS[setup].act }];
  if (item.kind === 'proposal') {
    if (item.can_tap) return [{ kind: 'answer', proposal: item.id }];
    if (item.conversation_id != null) return [{ kind: 'reply', here: item.conversation_id === open }];
    return [];
  }
  if (item.kind === 'watch' && (item.state === 'running' || item.state === 'stopped')) {
    return [{ kind: 'pause', watch: item.id }, { kind: 'cancel', watch: item.id }];
  }
  if (item.kind === 'watch' && item.state === 'on_hold') return [{ kind: 'resume', watch: item.id }, { kind: 'cancel', watch: item.id }];
  if (item.kind === 'open_errand' && item.state === 'done') return [];
  if (item.kind === 'open_errand') return [{ kind: 'cancel_reminder', reminder: item.id, fired: false }];
  if (item.kind === 'reminder' || item.kind === 'standing_errand') {
    const cancel: Offer = { kind: 'cancel_reminder', reminder: item.id, fired: item.state !== 'running' };
    return item.repeats ? [{ kind: 'method', reminder: item.id, current: item.method ?? null }, cancel] : [cancel];
  }
  if (item.kind === 'action' && item.can_undo === true && !item.undone) return [{ kind: stops(item) ? 'stop' : 'undo', action: item.id }];
  return [];
}

/** How a taken Undo stands, in words. */
export const UNDONE: Record<UndoHow, string> = {
  undoing: 'Undoing…',
  undone: 'Undone',
  waiting_on_you: 'Undo waits on your yes',
  gone: 'Already gone, nothing undone',
};

const STOPPED: Record<UndoHow, string> = {
  ...UNDONE,
  undoing: 'Cancelling…',
  undone: 'Cancelled',
  gone: 'Already started or gone, nothing cancelled',
};

/** How a taken Undo stands, in words, or null when it was never taken. */
export function undoneWord(item: WorkItem): string | null {
  return item.undone ? (stops(item) ? STOPPED : UNDONE)[item.undone.how] ?? null : null;
}

/** What an Undo (or a Cancel, `stop`) the person just pressed did, in words. */
export function undoResult(how: UndoDone['how'], stop = false): string {
  if (how === 'waiting_on_you') return 'Taking it back is a delete, so it waits on your yes. Reply to her to agree.';
  return (stop ? STOPPED : UNDONE)[how];
}

const REFUSED: Record<string, string> = {
  no_undo: "This can't be undone.",
  already_undone: 'Already undone.',
  refused: "She couldn't undo it.",
};

/** Why a board action did not go through, from its status and refusal code. */
export function whyNot(status: number | undefined, code: string | undefined): string {
  const refused = code === undefined ? undefined : REFUSED[code];
  if (status === 409 && refused) return refused;
  if (status === 404) return "It's no longer there.";
  if (status === 429) return 'Too many at once. Wait a moment.';
  if (status === undefined || status === 503) return "Couldn't reach her. Try again.";
  return "That didn't work. Try again.";
}
