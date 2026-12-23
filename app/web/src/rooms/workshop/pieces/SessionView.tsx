// A session piece: one of the person's Claude Code sessions, its screen shown as it runs (`model/session.ts`), kept
// scrolled to its newest line unless the person has scrolled up to read.
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import { sessionScreen } from '../../../api/sessions';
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

export function SessionView({ body }: { body: string }) {
  const session = sessionOf(body);
  const [shown, setShown] = useState<Shown | null>(null);
  useEffect(() => {
    if (!session) return;
    setShown(null);
    const stop = new AbortController();
    void follow(session, setShown, FOLLOW, stop.signal);
    return () => stop.abort();
  }, [body]);
  if (!session) return <div class="pbody plain"><p>{body}</p></div>;
  if (!shown) return <div class="pbody session"><span class="meta">Reading the session…</span></div>;
  const away = shown.state === 'live' ? null : NOT_LIVE[shown.state];
  return (
    <div class="pbody bleed session" data-state={shown.state}>
      <div class="ppad">
        {away ? <Status tone={away.tone} word={away.word}>{away.then}</Status>
          : <Status tone={TONES[shown.status ?? 'unknown']} word={STATUS[shown.status ?? 'unknown']}>Claude Code{shown.truncated ? ' · latest lines' : ''}</Status>}
      </div>
      {shown.text && <Screen text={shown.text} />}
    </div>
  );
}
