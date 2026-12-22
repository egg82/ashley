// A chat, at `/chat/<id>`: its title, its conversations' turns oldest first with a quiet divider where each began, each result
// under the turn that made it, and the composer, which sends in this chat. The turns draw as the stream's do (`her/Thread.tsx`).
// At phone width it is one column.
import { useLocation } from 'preact-iso';
import { useEffect, useLayoutEffect, useRef } from 'preact/hooks';
import { person } from '../../session/session';
import { chatOf } from '../../shell/rooms';
import { state as voice } from '../../speech/voice';
import { Composer } from '../her/Composer';
import { Attach } from '../her/desk/Attach';
import { useDrops } from '../her/desk/useDrops';
import { Thread } from '../her/Thread';
import { when } from '../her/where';
import { ChatHead } from './ChatHead';
import { dropInChat, leftChat } from './drop';
import { closeLarge, Large } from './Large';
import {
  enterChat, hasMore, leaveChat, loadChat, loadState, readFurtherBack, readingMore, refresh, send, sending, summary, talking, talks, thinking,
} from './openChat';
import { AddLink } from './AddLink';
import { Results } from './Results';
import { Toast } from './Toast';
import { TurnUndo } from './TurnUndo';
import { editing } from './editing';

function Gone({ missing }: { missing: boolean }) {
  return (
    <div class="chat-down" role="alert">
      <b>{missing ? "That chat isn't here." : "Can't reach Ashley right now."}</b>
      {missing ? <a class="btn" href="/">Back to Home</a> : <button class="btn" type="button" onClick={() => void loadChat()}>Try again</button>}
    </div>
  );
}

function Turns({ name }: { name: string }) {
  const all = talks.value;
  const empty = all.every((t) => !t.lines.length) && !thinking.value;
  return (
    <>
      {hasMore.value && (
        <p class="past-note meta">
          {readingMore.value ? 'Reading further back…' : <button class="linkish" type="button" onClick={() => void readFurtherBack()}>Further back</button>}
        </p>
      )}
      {all.map((t, i) => {
        const last = i === all.length - 1;
        return (
          <section key={t.conversation ?? 'new'} class="chat-talk thread" aria-label={`Conversation from ${t.at}`}>
            {t.lines.length > 0 && i > 0 && <div class="past-divider" role="separator"><span>{when(t.at)}</span></div>}
            <Thread lines={t.lines} name={name} thinking={last && thinking.value} conversation={t.conversation}
              answer={last ? (words) => void send(words) : undefined} readBack={refresh}
              under={(l) => {
                const ids = l.turn === undefined ? undefined : t.pieces.get(l.turn);
                return <><Results ids={ids} /><TurnUndo lines={t.lines} line={l} ids={ids} /></>;
              }} />
          </section>
        );
      })}
      {empty && <p class="chat-quiet meta">Nothing yet. Say what you want to work on.</p>}
    </>
  );
}

export function ChatRoom() {
  const { path, url } = useLocation();
  const id = chatOf(path);
  useEffect(() => {
    if (id === null) return;
    enterChat(id);
    return () => {
      closeLarge();
      editing.value = null;
      leftChat(id);
      leaveChat();
    };
  }, [id]);
  const state = id === null ? 'missing' : loadState.value;
  const scroll = useRef<HTMLDivElement>(null);
  const size = talks.value.reduce((n, t) => n + t.lines.length, 0);
  // A new line, her starting to think here, or her voice's control appearing keeps the newest at the foot in view.
  useLayoutEffect(() => {
    const el = scroll.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [size, thinking.value, voice.value?.phase, state]);
  // A link to `#piece-<id>` brings that piece into view once the chat has been read.
  useEffect(() => {
    const at = url.split('#')[1];
    if (state === 'ready' && at) document.getElementById(at)?.scrollIntoView({ block: 'center' });
  }, [url, state]);
  const composer = { thread: `chat:${id ?? 0}`, disabled: sending.value || state !== 'ready', send, talking };
  const drops = useDrops(composer.thread, send, dropInChat);
  return (
    <div class={drops.over ? 'chat-room dropping' : 'chat-room'} {...drops.handlers}>
      <ChatHead />
      <div class="chat-scroll" ref={scroll} aria-live="polite">
        <div class="chat-col">
          {state === 'loading' && <p class="chat-quiet meta">Reading…</p>}
          {(state === 'missing' || state === 'unreachable' || state === 'failed') && <Gone missing={state === 'missing'} />}
          {state === 'ready' && <Turns name={person.value?.name ?? ''} />}
        </div>
      </div>
      <div class="chat-foot"><div class="chat-col"><Composer {...composer} ask="Message Ashley" /><div class="chat-adds"><Attach disabled={composer.disabled} from={composer.thread} onFiles={(f) => void drops.files(f)} /><AddLink key={id ?? 0} disabled={composer.disabled} /></div></div></div>
      <Large />
      <Toast />
    </div>
  );
}
