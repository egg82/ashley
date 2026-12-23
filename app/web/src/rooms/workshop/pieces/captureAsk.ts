// Which window of a capture is asked for, and when: each ask makes the server read the file from its start, so a wish is
// asked once it has settled, and never while another is being answered.
import type { Span } from './capture';

/** How long a zoom or a drag rests before its window is asked for. */
export const SETTLE_MS = 250;

export interface Asker {
  /** Asks for `window` (null for all of it) once no other wish has come for `SETTLE_MS`, or `now`. */
  want: (window: Span | null, now?: boolean) => void;
  stop: () => void;
}

/** `told` hears each answer, and whether another wish is still to be asked; a failed ask answers 'failed'. */
export function asker<A>(ask: (window: Span | null, abort: AbortSignal) => Promise<A>, told: (answer: A | 'failed', more: boolean) => void): Asker {
  const over = new AbortController();
  let wish: { window: Span | null } | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let busy = false;
  const next = async () => {
    if (busy || timer !== undefined || !wish || over.signal.aborted) return;
    const { window } = wish;
    wish = null;
    busy = true;
    const answer = await ask(window, over.signal).catch(() => 'failed' as const);
    busy = false;
    if (over.signal.aborted) return;
    told(answer, wish !== null);
    void next();
  };
  return {
    want(window, now = false) {
      wish = { window };
      clearTimeout(timer);
      timer = setTimeout(() => { timer = undefined; void next(); }, now ? 0 : SETTLE_MS);
    },
    stop() {
      clearTimeout(timer);
      over.abort();
    },
  };
}
