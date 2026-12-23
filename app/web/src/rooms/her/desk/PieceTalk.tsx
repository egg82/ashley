// The bench's talk under a piece on the phone: her room's lines and composer on the bench's own thread, sending through
// `sendTalk` so the open piece rides on each message (`model/pointing.ts`).
import { useLayoutEffect, useRef } from 'preact/hooks';
import { person } from '../../../session/session';
import { rules } from '../../workshop/model/benches';
import {
  benchEarlier, benchTalking, rereadTalk, retryTalk, sendTalk, talkConversation, talkLines, talkSending, talkStartedAt, talkState,
  talkThinking,
} from '../../workshop/model/talk';
import { Composer } from '../Composer';
import { Divider, Earlier } from '../Earlier';
import { Thread } from '../Thread';
import { useEarlier } from '../useEarlier';
import { PERSON_SOURCES } from '../../../session/parts';

export function PieceTalk({ thread: talkThread, closed }: { thread: string; closed: boolean }) {
  const thread = useRef<HTMLDivElement>(null);
  const state = talkState.value;
  const shown = talkLines.value;
  const thinking = talkThinking.value;
  useLayoutEffect(() => {
    const el = thread.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [shown.length, thinking, state]);
  const open = talkConversation.value;
  const { before, reading, more, nearTop } = useEarlier(benchEarlier, thread, open, state === 'ready');
  const began = talkStartedAt.value ?? shown[0]?.at;
  return (
    <>
      <div class="thread wthread" ref={thread} aria-live="polite" onScroll={nearTop}>
        {state === 'loading' && <p class="chat-quiet meta">Reading…</p>}
        {(state === 'unreachable' || state === 'failed') && (
          <div class="chat-down" role="alert">
            <b>{state === 'failed' ? "What you've said here didn't load." : "Can't reach Ashley right now."}</b>
            <button class="btn" type="button" onClick={() => void retryTalk()}>Try again</button>
          </div>
        )}
        {state === 'ready' && <Earlier open={open} more={more} stream={benchEarlier} />}
        {state === 'ready' && before > 0 && began && shown.length > 0 && <Divider at={began} channel="web" place={null} />}
        {state === 'ready' && <Thread sources={PERSON_SOURCES} lines={shown} name={person.value?.name ?? ''} thinking={thinking} conversation={open}
          answer={closed ? undefined : (words) => void sendTalk(words)} readBack={rereadTalk} />}
        {state === 'ready' && reading !== 'loading' && before === 0 && !shown.length && !thinking && (
          <p class="chat-quiet meta">Ask her about this piece.</p>
        )}
      </div>
      {!closed && <Composer thread={talkThread} disabled={talkSending.value || state !== 'ready'} send={sendTalk} talking={benchTalking}
        ask="Ask Ashley about this" voice={false} attachMax={rules.value?.kinds.find((k) => k.name === 'document')?.max_chars} />}
    </>
  );
}
