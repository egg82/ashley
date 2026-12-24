// A chat's bench view, at `/chat/<id>/bench`: the chat for a screen on the bench, read standing with hands busy. Its newest
// result is on the stage at full size (a 3D model takes it) with its version and the way to the others, the last lines are
// captioned in large type (`BenchCaption.tsx`), the chat's other results are chips that switch the stage, and the composer is a large talk button with typing folded away. It has no
// sidebar, only a way out. It reads and stays current as the chat page does (`openChat.ts`), and the result on the stage
// has the chat view's controls (`ResultControls.tsx`). A model on the stage carries
// a marker on each part; "this one" is the part tapped or the one she pointed at (`thisOne.ts`), named under her line.
// The head says her state as the top bar does, which this view has none of.
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { person } from '../../session/session';
import { onStaged } from '../../session/live';
import { benchChatShown } from '../../session/screen';
import { Presence } from '../../shell/frame/Presence';
import { chatBenchOf } from '../../shell/rooms';
import { TalkButton, TalkLine } from '../../speech/TalkButton';
import { Composer } from '../her/Composer';
import { rules } from '../workshop/model/benches';
import { KindIcon } from '../workshop/pieces/KindIcon';
import { PieceBody } from '../workshop/pieces/renderers';
import { BenchCaption } from './BenchCaption';
import { ResultControls } from './ResultControls';
import { SaveToggle } from './Results';
import { bench, benchClosed, enterChat, leaveChat, loadChat, loadState, piecesById, refresh, send, sending, summary, talking, talks } from './openChat';
import { StageVersions } from './StageVersions';
import { isModel } from '../workshop/pieces/modelFacts';
import { chipVersion, chosen, herPick, newest, pickOf, resultsOf, staged } from './stage';
import { PartMarking } from '../workshop/solid/marks';
import { Plan } from '../workshop/pieces/plan';
import { markedOn, partsOf, tapOn, tapped } from './thisOne';

function Head({ id }: { id: number }) {
  const title = summary.value?.title;
  return (
    <header class="gb-head">
      <div>
        <h1>{title ?? 'Chat'}</h1>
        {bench.value && bench.value.bench.title !== title && <p class="meta">{bench.value.bench.title}</p>}
      </div>
      <div class="gb-tools">
        <Presence />
        <a class="btn gb-exit" href={`/chat/${id}`}><span aria-hidden="true">{'←'}</span> Back to the chat</a>
      </div>
    </header>
  );
}

/** The newest result, a 3D model of its turn first. */
function lead(): BenchPiece | null {
  return newest(talks.value, piecesById.value, (p) => { const k = rules.value?.kinds.find((x) => x.name === p.kind); return k !== undefined && isModel(k); });
}

function Chips({ picked }: { picked: number | undefined }) {
  const all = resultsOf(talks.value, piecesById.value);
  if (all.length < 2) return null;
  const top = lead();
  return (
    <nav class="gb-chips" aria-label="Other results here">
      {all.slice().reverse().map((p) => {
        const kind = rules.value?.kinds.find((k) => k.name === p.kind);
        const version = chipVersion(p, all);
        return (
          <button key={p.id} class="gb-chip" type="button" aria-pressed={p.id === picked} title={p.title}
            onClick={() => { chosen.value = pickOf(p.id, top); }}>
            <span class="chat-piece-glyph" aria-hidden="true"><KindIcon kind={kind} /></span>
            <span class="gb-chip-title">{p.title}</span>
            {version && <span class="meta">{version}</span>}
          </button>
        );
      })}
    </nav>
  );
}

function onStage(): BenchPiece | null {
  return staged(piecesById.value, resultsOf(talks.value, piecesById.value), chosen.value, lead());
}

const plan = {
  find: (id: number) => {
    const piece = piecesById.value.get(id);
    return piece && { title: piece.title, go: () => { chosen.value = pickOf(id, lead()); } };
  },
};

function Stage() {
  const at = bench.value?.bench.id;
  const shown = onStage();
  if (at === undefined || !shown) return <div class="gb-stage empty"><p class="gb-quiet">Nothing to show yet. Ask her for something and it shows up here.</p></div>;
  const kind = rules.value?.kinds.find((k) => k.name === shown.kind);
  const parts = kind && isModel(kind) ? partsOf(shown) : [];
  const marks = parts.length ? { marked: markedOn(shown, tapped.value)?.part ?? null, pick: (part: string) => { tapped.value = tapOn(shown, part); } } : null;
  return (
    <>
      <section class="gb-stage" id={`piece-${shown.id}`} aria-label={shown.title}>
        <header class="chat-piece-head">
          <span class="chat-piece-glyph" aria-hidden="true"><KindIcon kind={kind} /></span>
          <b>{shown.title}</b>
          <span class="meta">{kind?.label ?? shown.kind}</span>
          <span class="chat-piece-tools"><SaveToggle key={shown.id} bench={at} piece={shown} /></span>
        </header>
        {chosen.value === shown.id && (
          <button class="btn gb-newest" type="button" onClick={() => { chosen.value = null; }}>Back to the newest</button>
        )}
        <StageVersions piece={shown} lead={lead()} />
        <PartMarking.Provider value={marks}>
          <PieceBody bench={at} piece={shown} kind={kind} closed={benchClosed.value} reread={refresh} />
        </PartMarking.Provider>
        {marks && <p class="gb-hint">Tap a marker to say which part “this one” is.</p>}
        <ResultControls key={shown.id} bench={at} piece={shown} kind={kind} closed={benchClosed.value} reread={refresh} />
      </section>
      <Chips picked={shown.id} />
    </>
  );
}

function Foot() {
  const disabled = sending.value || loadState.value !== 'ready';
  const [held, setHeld] = useState(false);
  const thread = `chat:${summary.value?.id ?? 0}`;
  return (
    <div class="gb-foot">
      <div class="gb-talk">
        <TalkButton talk={talking} disabled={disabled} onHeld={setHeld} />
        <span class="gb-talk-say">Hold to talk</span>
      </div>
      <TalkLine talk={talking} held={held} />
      <details class="gb-type">
        <summary>Type instead</summary>
        <Composer thread={thread} disabled={disabled} send={send} talking={talking} ask="Message Ashley" voice={false} />
      </details>
    </div>
  );
}

export function ChatBench() {
  const { path } = useLocation();
  const id = chatBenchOf(path);
  useEffect(() => {
    if (id === null) return;
    chosen.value = null;
    tapped.value = null;
    enterChat(id);
    benchChatShown.value = id;
    const stop = onStaged((chat, piece) => { chosen.value = herPick(id, chat, piece, lead(), chosen.value); });
    return () => { stop(); benchChatShown.value = null; tapped.value = null; leaveChat(); };
  }, [id]);
  if (id === null) return null;
  const state = loadState.value;
  const shown = onStage();
  return (
    <div class="gb">
      <Head id={id} />
      {state === 'loading' && <p class="gb-quiet">Reading…</p>}
      {(state === 'missing' || state === 'unreachable' || state === 'failed') && (
        <div class="chat-down" role="alert">
          <b>{state === 'missing' ? "That chat isn't here." : "Can't reach Ashley right now."}</b>
          {state === 'missing' ? <a class="btn" href="/">Back to Home</a> : <button class="btn" type="button" onClick={() => void loadChat()}>Try again</button>}
        </div>
      )}
      {state === 'ready' && (
        <div class="gb-grid">
          <div class="gb-main"><Plan.Provider value={plan}><Stage /></Plan.Provider></div>
          <BenchCaption mark={shown ? markedOn(shown, tapped.value) : null} />
          <Foot />
        </div>
      )}
    </div>
  );
}
