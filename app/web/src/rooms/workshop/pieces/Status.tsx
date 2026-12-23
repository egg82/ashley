// The one line that says how something is going, for a job, a session, a run, an install and anything a page can't
// reach: a dot, a word, and then what else is known (who, when). The word always says what the dot's colour does.
import type { ComponentChildren } from 'preact';

/** `on` is going now, `ok` ended well, `wait` needs a person, `bad` couldn't, `off` is over or not begun, `unknown` nobody recorded. */
export type Tone = 'on' | 'ok' | 'wait' | 'bad' | 'off' | 'unknown';

export function Status({ tone, word, children }: { tone: Tone; word: ComponentChildren; children?: ComponentChildren }) {
  return (
    <p class="pstatus" data-tone={tone}>
      <span class="pstatus-dot" aria-hidden="true" />
      <b>{word}</b>
      {children && <span class="meta">{children}</span>}
    </p>
  );
}

/** The one row of actions at the foot of a body: what it is about on the left, its buttons on the right. */
export function Foot({ say, children }: { say?: ComponentChildren; children?: ComponentChildren }) {
  return (
    <div class="pfoot">
      {say && <span class="pfoot-say">{say}</span>}
      {children && <span class="pfoot-acts">{children}</span>}
    </div>
  );
}
