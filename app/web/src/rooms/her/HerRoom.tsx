// Home, at `/`: a greeting with what is true now, the composer, the capture row, what waits on the person and what she is
// doing from the board's lanes, the house at a glance, and the open conversation on the person's web thread. Scrolling up
// past the open conversation reads the person's earlier ones in above it, read only, under a divider each. Typing here
// starts in that stream. At phone width the same parts are laid out as the Pocket (`desk/Pocket.tsx`) under the greeting.
import { useEffect, useLayoutEffect, useRef } from 'preact/hooks';
import { PHONE, useMedia } from '../../components/useMedia';
import { watchHouse } from '../../session/house';
import { person } from '../../session/session';
import { loadWork } from '../../session/work';
import {
  conversationId, enterRoom, leaveRoom, lines, loadChat, loadState, refresh, send, sending, standing, startedAt, talking, threadThinking,
} from './chat';
import { Composer } from './Composer';
import { continueReset } from './continue';
import { ContinueChat } from './ContinueChat';
import { Pocket } from './desk/Pocket';
import { useDrops } from './desk/useDrops';
import { Divider, Earlier } from './Earlier';
import { AtHome } from './home/AtHome';
import { Capture } from './home/Capture';
import { Greeting } from './home/Greeting';
import { Lanes } from './home/Lanes';
import { WhereYouLeftOff } from './home/WhereYouLeftOff';
import { chatEarlier, earlierReset } from './past';
import { Thread } from './Thread';
import { useEarlier } from './useEarlier';
import { PERSON_SOURCES } from '../../session/parts';

function Down({ failed }: { failed: boolean }) {
  return (
    <div class="chat-down" role="alert">
      <b>{failed ? "What you've said to her didn't load." : "Can't reach Ashley right now."}</b>
      <button class="btn" type="button" onClick={() => void loadChat()}>Try again</button>
    </div>
  );
}

export function HerRoom() {
  useEffect(() => {
    earlierReset();
    continueReset();
    enterRoom();
    void loadWork();
    const stopHouse = watchHouse();
    return () => {
      stopHouse();
      leaveRoom();
    };
  }, []);
  const state = loadState.value;
  const shown = lines.value;
  const thinking = threadThinking.value;
  const thread = useRef<HTMLDivElement>(null);
  // A new line, or her starting to think here, keeps the newest at the foot in view.
  useLayoutEffect(() => {
    const el = thread.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [shown.length, thinking]);
  const open = conversationId.value;
  const ready = state === 'ready';
  const began = startedAt.value ?? shown[0]?.at;
  const { before, reading, more, nearTop } = useEarlier(chatEarlier, thread, open, ready);
  const phone = useMedia(PHONE);
  const pane = (
    <div class="thread" ref={thread} aria-live="polite" onScroll={nearTop}>
      {state === 'loading' && <p class="chat-quiet meta">Reading…</p>}
      {(state === 'unreachable' || state === 'failed') && <Down failed={state === 'failed'} />}
      {ready && (
        <Earlier open={open} more={more}
          under={(c) => <ContinueChat conversation={c.id} standing={c} lines={c.lines} busy={false} />} />
      )}
      {ready && before > 0 && began && <Divider at={began} channel="web" place={null} />}
      {ready && <Thread lines={shown} name={person.value?.name ?? ''} thinking={thinking} conversation={open} answer={(words) => void send(words)} readBack={refresh} sources={PERSON_SOURCES} />}
      {ready && open !== null && <ContinueChat conversation={open} standing={standing.value} lines={shown} busy={sending.value || thinking} />}
      {ready && reading !== 'loading' && before === 0 && !shown.length && !thinking && (
        <p class="chat-quiet meta">Nothing yet. Whatever you say to her, here or anywhere else, shows up here.</p>
      )}
    </div>
  );
  const composer = { thread: `person:${person.value?.id ?? 0}:web`, disabled: sending.value || state !== 'ready', send, talking };
  const drops = useDrops(composer.thread, composer.send);
  return (
    <div class={`her-room home${drops.over ? ' dropping' : ''}`} {...drops.handlers}>
      <div class="her-interrupt" data-interrupt="top" />
      {phone ? <Pocket open={open} head={<><Greeting /><WhereYouLeftOff /></>} thread={pane} composer={composer} /> : (
        <div class="home-page">
          <Greeting />
          <Composer {...composer} />
          <Capture thread={composer.thread} disabled={composer.disabled} onFiles={(files) => void drops.files(files)} />
          <Lanes open={open} />
          <WhereYouLeftOff />
          <AtHome />
          <section class="home-talk" aria-label="Talk with her">
            <h2>Talking with her</h2>
            {pane}
          </section>
        </div>
      )}
    </div>
  );
}
