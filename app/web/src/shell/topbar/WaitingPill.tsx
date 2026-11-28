// "N waiting": what waits on the person, opening the board at its Waiting lane. Where the board is folded it opens the fold.
import { waitingOn } from '../../session/work';

function lane(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-lane="waiting"]');
}

function showWaiting(): void {
  if (!lane()) document.querySelector<HTMLElement>('[aria-controls="desk-fold-board"][aria-expanded="false"]')?.click();
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const el = lane();
    el?.scrollIntoView({ block: 'start' });
    el?.focus();
  }));
}

export function WaitingPill() {
  const n = waitingOn.value;
  if (n === 0) return null;
  return <button class="pill warn" type="button" onClick={showWaiting}><span class="dot" aria-hidden="true" />{n} waiting</button>;
}
