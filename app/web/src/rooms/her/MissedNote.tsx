// Why a message of the person's got no reply, in the words every view of the line says it.
import type { Missed } from './overlay';

const MISSED: Record<Missed, string> = {
  refused: 'She declined to answer that.',
  unreachable: "Can't reach Ashley, so she didn't get that. Try sending it again.",
  failed: "That didn't send. Try sending it again.",
  stalled: "She didn't finish that one. Try sending it again.",
  retrying: "She couldn't finish that and is trying again.",
  unfinished: "She couldn't finish that. Ask again if you still want it.",
  too_big: 'That was too big to do in one go. Try asking for a smaller part.',
};

/** Missed states that are a status, not a failed send: a quiet line beside the message, as a receipt is. */
const STATUS: ReadonlySet<Missed> = new Set<Missed>(['retrying', 'unfinished', 'too_big']);

export function MissedNote({ missed }: { missed: Missed }) {
  return STATUS.has(missed)
    ? <p class="receipt receipt-done" role="status">{MISSED[missed]}</p>
    : <div class="m-err" role="alert">{MISSED[missed]}</div>;
}
