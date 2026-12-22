// "N waiting": what waits on the person; it opens the board, where the Waiting lane is first.
import { waitingOn } from '../../session/work';

export function WaitingPill() {
  const n = waitingOn.value;
  if (n === 0) return null;
  return <a class="pill warn" href="/board"><span class="dot" aria-hidden="true" />{n} waiting</a>;
}
