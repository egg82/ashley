// One of the person's Claude Code sessions, its screen shown as it runs (`model/session.ts`), kept scrolled to its
// newest line unless the person has scrolled up to read: as a session piece, and on the card of a bench job.
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { jobScreen, sessionScreen, type JobRef } from '../../../api/sessions';
import { Status, type Tone } from './Status';
import { browserFollow, follow, sessionOf, type ScreenState, type ScreenStatus, type Shown } from '../model/session';

const STATUS: Record<ScreenStatus, string> = { idle: 'Idle', working: 'Working', blocked: 'Waiting for you', done: 'Done', unknown: 'Running' };
const TONES: Record<ScreenStatus, Tone> = { idle: 'off', working: 'on', blocked: 'wait', done: 'ok', unknown: 'on' };
const NOT_LIVE: Record<Exclude<ScreenState, 'live'>, { tone: Tone; word: string; then?: string }> = {
  gone: { tone: 'off', word: 'This session has ended' },
  not_connected: { tone: 'wait', word: 'Not connected', then: 'Connect your Claude Code bridge in Connections to see it.' },
  unknown_machine: { tone: 'wait', word: 'Machine not connected', then: 'Nothing is connected under its name now. Check it in Connections.' },
  unreachable: { tone: 'bad', word: "Can't reach your machine right now", then: 'Trying again.' },
  refused: { tone: 'wait', word: 'Turned away', then: 'Your bridge refused the connection. Check it in Connections.' },
};
const FOLLOW = browserFollow(sessionScreen);

function Screen({ text }: { text: string }) {
  const box = useRef<HTMLPreElement>(null);
  const pinned = useRef(true);
  useLayoutEffect(() => {
    const el = box.current;
    if (el && pinned.current) el.scrollTop = el.scrollHeight;
  }, [text]);
  const scrolled = () => {
    const el = box.current;
    if (el) pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 8;
  };
  return <pre class="session-screen" ref={box} tabIndex={0} aria-label="Session output" onScroll={scrolled}>{text}</pre>;
}

/** The followed session's status and screen. `start` follows it until `signal` aborts, and is called again when `id`
 *  changes. `said` is a status word the card already shows, which is not said twice; `piece` draws it as a piece's
 *  whole body. */
function Followed({ id, start, said, piece = false }: { id: string; start: (el: Element, show: (s: Shown) => void, signal: AbortSignal) => Promise<void>; said?: string; piece?: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState<Shown | null>(null);
  useEffect(() => {
    setShown(null);
    const stop = new AbortController();
    void start(box.current!, setShown, stop.signal);
    return () => stop.abort();
  }, [id]);
  if (shown?.state === 'none') return null;
  const base = piece ? 'pbody session' : 'job-session session pstack';
  if (!shown) return <div class={base} ref={box}><span class="meta">Reading the session…</span></div>;
  const away = shown.state === 'live' ? null : NOT_LIVE[shown.state];
  const word = STATUS[shown.status ?? 'unknown'];
  const status = away ? <Status tone={away.tone} word={away.word}>{away.then}</Status>
    : word !== said && <Status tone={TONES[shown.status ?? 'unknown']} word={word}>Claude Code{shown.truncated ? ' · latest lines' : ''}</Status>;
  return (
    <div class={piece ? 'pbody bleed session' : base} ref={box} data-state={shown.state}>
      {piece ? <div class="ppad">{status}</div> : status}
      {shown.text && <Screen text={shown.text} />}
    </div>
  );
}

export function SessionView({ body }: { body: string }) {
  const session = sessionOf(body);
  if (!session) return <div class="pbody plain"><p>{body}</p></div>;
  return <Followed piece id={body} start={(_, show, signal) => follow(session, show, FOLLOW, signal)} />;
}

/** The session a bench job runs in, on the job's card: asked for only while the card is on screen. */
export function JobSession({ bench, job, said }: JobRef & { said?: string }) {
  return <Followed id={`${bench}/${job}`} said={said}
    start={(el, show, signal) => follow<JobRef>({ bench, job }, show, browserFollow(jobScreen, { el, signal }), signal)} />;
}
