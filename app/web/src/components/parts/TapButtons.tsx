// Agree and No thanks, side by side: the one drawing of the two, on every screen that answers a proposal by a tap.
import type { Tap } from '../../session/answers';

/** Both buttons are off while either works; `answer` is told which was pressed. */
export function TapButtons({ working, answer }: { working: Tap | null; answer: (tap: Tap) => void }) {
  const busy = working !== null;
  return (
    <span class="tap">
      <button class="agree-btn" type="button" disabled={busy} onClick={() => answer('agree')}>
        {working === 'agree' ? 'Agreeing…' : 'Agree'}
      </button>
      <button class="btn sm ghost" type="button" disabled={busy} onClick={() => answer('decline')}>
        {working === 'decline' ? 'Dropping…' : 'No thanks'}
      </button>
    </span>
  );
}
