// One of the person's Claude Code sessions followed while it is shown, named by a session piece's body or by a bench
// job: the page asks the server for its screen, again after the wait each answer gives, and not at all while the page is
// hidden (nor, for a card that watches for it, while the card is off screen). The last screen stays shown when the
// bridge stops answering or the session ends.
import type { SessionRef, SessionScreen } from '../../../api/sessions';

export type ScreenState = SessionScreen['state'];
export type ScreenStatus = NonNullable<SessionScreen['status']>;

/** What the card shows: the state of the last answer (`none`: there is no session to show), the session's status and
 *  screen from the last `live` one (empty before any), and whether that screen left older lines out. */
export type Shown = { state: ScreenState | 'none'; status: ScreenStatus | null; text: string; truncated: boolean };

const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
/** How long to wait after a request that failed in the page (offline, signed out) before asking again. */
export const FAILED_MS = 20000;

/** The session a piece's body names and the machine it is on (null: the default one), or null for a body that is not a
 *  session reference (the server checks bodies, but an id goes into a URL, so the page checks it too). */
export function sessionOf(body: string): SessionRef | null {
  try {
    const got: unknown = JSON.parse(body);
    if (!got || typeof got !== 'object' || Array.isArray(got)) return null;
    const { source, session, machine } = got as Record<string, unknown>;
    if (source !== 'herdr' || typeof session !== 'string' || !ID.test(session)) return null;
    if (machine !== undefined && (typeof machine !== 'string' || machine.length < 1)) return null;
    return { id: session, machine: machine ?? null };
  } catch {
    return null;
  }
}

export type Follow<R = SessionRef> = {
  read: (session: R, seen: string | null, signal: AbortSignal) => Promise<SessionScreen | null>;
  wait: (ms: number, signal: AbortSignal) => Promise<void>;
  visible: () => boolean;
  shown: (signal: AbortSignal) => Promise<void>;
};

/** Ask for `session`'s screen until `signal` aborts or a read answers null, calling `show` after each answer. */
export async function follow<R = SessionRef>(session: R, show: (s: Shown) => void, deps: Follow<R>, signal: AbortSignal): Promise<void> {
  let seen: string | null = null;
  let last: Shown = { state: 'live', status: null, text: '', truncated: false };
  while (!signal.aborted) {
    if (!deps.visible()) {
      await deps.shown(signal);
      continue;
    }
    let again = FAILED_MS;
    try {
      const got = await deps.read(session, seen, signal);
      if (got === null) {
        show({ ...last, state: 'none' });
        return;
      }
      again = got.again_ms;
      if (got.state === 'live') {
        seen = got.digest ?? null;
        last = { state: 'live', status: got.status ?? null, text: got.text ?? last.text, truncated: got.text === null ? last.truncated : got.truncated };
      } else {
        seen = null;
        last = { ...last, state: got.state };
      }
    } catch {
      if (signal.aborted) return;
      seen = null;
      last = { ...last, state: 'unreachable' };
    }
    show(last);
    await deps.wait(again, signal);
  }
}

/** `follow`'s needs in a browser: fetch, a timer, and the page's visibility. With `card`, the card's element must be
 *  on screen too, watched until `card.signal` aborts. */
export function browserFollow<R = SessionRef>(read: Follow<R>['read'], card?: { el: Element; signal: AbortSignal }): Follow<R> {
  let inView = !card;
  const moved = new Set<() => void>();
  if (card) {
    const watch = new IntersectionObserver((entries) => {
      inView = entries[entries.length - 1]!.isIntersecting;
      moved.forEach((check) => check());
    });
    watch.observe(card.el);
    card.signal.addEventListener('abort', () => watch.disconnect(), { once: true });
  }
  const visible = () => inView && document.visibilityState === 'visible';
  return {
    read,
    wait: (ms, signal) => new Promise((done) => {
      const timer = setTimeout(done, ms);
      signal.addEventListener('abort', () => { clearTimeout(timer); done(); }, { once: true });
    }),
    visible,
    shown: (signal) => new Promise((done) => {
      const back = () => { if (visible()) finish(); };
      const finish = () => { document.removeEventListener('visibilitychange', back); moved.delete(back); done(); };
      document.addEventListener('visibilitychange', back);
      moved.add(back);
      signal.addEventListener('abort', finish, { once: true });
    }),
  };
}
