// A chat's bench view, at `/chat/<id>/bench`: the chat for a screen on the bench, read standing with hands busy. Its newest
// result is on the stage at full size (a 3D model takes it), her last line is captioned in large type, the chat's other
// results are chips that switch the stage, and the composer is a large talk button with typing folded away. It has no
// sidebar, only a way out. It reads and stays current as the chat page does (`openChat.ts`).
import { useLocation } from 'preact-iso';
import { useEffect, useState } from 'preact/hooks';
import type { BenchPiece } from '../../api/types';
import { person } from '../../session/session';
import { chatBenchOf } from '../../shell/rooms';
import { TalkButton, TalkLine } from '../../speech/TalkButton';
import { Composer } from '../her/Composer';
import { LineText } from '../her/Markdown';
import { rules } from '../workshop/model/benches';
import { glyphOf, PieceBody } from '../workshop/pieces/renderers';
import { SaveToggle } from './Results';
import { bench, enterChat, leaveChat, loadChat, loadState, piecesById, send, sending, summary, talking, talks } from './openChat';
import { isModel } from '../workshop/pieces/modelFacts';
import { captionOf, chosen, newest, resultsOf, staged } from './stage';

function Head({ id }: { id: number }) {
  const title = summary.value?.title;
  return (
    <header class="gb-head">
      <div>
        <h1>{title ?? 'Chat'}</h1>
        {bench.value && bench.value.bench.title !== title && <p class="meta">{bench.value.bench.title}</p>}
      </div>
      <a class="btn gb-exit" href={`/chat/${id}`}><span aria-hidden="true">{'←'}</span> Back to the chat</a>
    </header>
  );
}

function Caption() {
  const said = captionOf(talks.value);
  const name = person.value?.name ?? '';
  return (
    <section class="gb-caption" aria-label="Ashley's last line" aria-live="polite">
      <p class="gb-who">Ashley</p>
      {said ? <div class="gb-said"><LineText hers text={said.text} /></div> : <p class="gb-said quiet">{`Say what you want to work on${name ? `, ${name}` : ''}.`}</p>}
    </section>
  );
}

/** The newest result, a 3D model of its turn first. */
function lead(): BenchPiece | null {
  return newest(talks.value, piecesById.value, (p) => { const k = rules.value?.kinds.find((x) => x.name === p.kind); return k !== undefined && isModel(k); });
}

function Chips({ picked }: { picked: number | undefined }) {
  const all = resultsOf(talks.value, piecesById.value);
  if (all.length < 2) return null;
  const top = lead()?.id;
  return (
    <nav class="gb-chips" aria-label="Other results here">
      {all.slice().reverse().map((p) => {
        const kind = rules.value?.kinds.find((k) => k.name === p.kind);
        return (
          <button key={p.id} class="gb-chip" type="button" aria-pressed={p.id === picked} title={p.title}
            onClick={() => { chosen.value = p.id === top ? null : p.id; }}>
            <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
            <span class="gb-chip-title">{p.title}</span>
          </button>
        );
      })}
    </nav>
  );
}

function Stage() {
  const at = bench.value?.bench.id;
  const all = resultsOf(talks.value, piecesById.value);
  const shown = staged(all, chosen.value, lead());
  if (at === undefined || !shown) return <div class="gb-stage empty"><p class="gb-quiet">Nothing to show yet. Ask her for something and it lands here.</p></div>;
  const kind = rules.value?.kinds.find((k) => k.name === shown.kind);
  const saved = bench.value?.saved.some((s) => s.piece_id === shown.id) ?? false;
  return (
    <>
      <section class="gb-stage" id={`piece-${shown.id}`} aria-label={shown.title}>
        <header class="chat-piece-head">
          <span class="chat-piece-glyph" aria-hidden="true">{glyphOf(kind)}</span>
          <b>{shown.title}</b>
          <span class="meta">{kind?.label ?? shown.kind}</span>
          <span class="chat-piece-tools"><SaveToggle bench={at} piece={shown} saved={saved} /></span>
        </header>
        <PieceBody bench={at} piece={shown} kind={kind} />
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
    enterChat(id);
    return leaveChat;
  }, [id]);
  if (id === null) return null;
  const state = loadState.value;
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
          <div class="gb-main"><Stage /></div>
          <Caption />
          <Foot />
        </div>
      )}
    </div>
  );
}
