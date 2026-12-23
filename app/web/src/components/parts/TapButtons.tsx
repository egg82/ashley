// Agree and No thanks, side by side: the one drawing of the two, on every screen that answers a proposal by a tap.
import type { Tap } from '../../session/answers';

/** Her names for the two buttons, as the server sends them; null or absent for the usual word. */
export type Named = { yes_label?: string | null; no_label?: string | null };

/** Both buttons are off while either works; `answer` is told which was pressed. `named` is passed only where a line
 * written by code beside the buttons says what would run. */
export function TapButtons({ working, answer, named }: { working: Tap | null; answer: (tap: Tap) => void; named?: Named }) {
  const busy = working !== null;
  return (
    <span class="tap">
      <button class="agree-btn" type="button" disabled={busy} onClick={() => answer('agree')}>
        {working === 'agree' ? 'Agreeing…' : named?.yes_label ?? 'Agree'}
      </button>
      <button class="btn sm ghost" type="button" disabled={busy} onClick={() => answer('decline')}>
        {working === 'decline' ? 'Dropping…' : named?.no_label ?? 'No thanks'}
      </button>
    </span>
  );
}
