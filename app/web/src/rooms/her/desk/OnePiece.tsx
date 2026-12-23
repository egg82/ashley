// One piece of a bench at phone width, to look at and talk about, never to lay out: the piece as its kind draws it,
// read only, then hold-to-talk and the bench's talk. While it is open every message names it (`model/pointing.ts`).
import { useEffect, useState } from 'preact/hooks';
import { TalkButton, TalkLine } from '../../../speech/TalkButton';
import { benchState, detail, enterBench, leaveBench, loadBench } from '../../workshop/model/bench';
import { loadRules, rules } from '../../workshop/model/benches';
import { looking } from '../../workshop/model/pointing';
import { benchTalking, enterTalk, leaveTalk, talkSending, talkState } from '../../workshop/model/talk';
import { KindIcon } from '../../workshop/pieces/KindIcon';
import { Plan } from '../../workshop/pieces/plan';
import { PieceBody } from '../../workshop/pieces/renderers';
import { PieceTalk } from './PieceTalk';

export function OnePiece({ bench, piece, open, back }: { bench: number; piece: number; open: (piece: number) => void; back: () => void }) {
  const [held, setHeld] = useState(false);
  useEffect(() => {
    enterBench(bench);
    void loadRules();
    looking.value = piece;
    return () => {
      looking.value = null;
      leaveBench();
      leaveTalk();
    };
  }, [bench, piece]);
  const read = detail.value?.bench.id === bench ? detail.value : null;
  const thread = read?.bench.thread ?? null;
  useEffect(() => {
    if (thread) enterTalk(bench, thread);
  }, [bench, thread]);
  const shown = read?.pieces.find((p) => p.id === piece);
  const kind = rules.value?.kinds.find((k) => k.name === shown?.kind);
  const closed = read?.bench.closed_at != null;
  const plan = {
    find: (id: number) => {
      const live = read?.pieces.find((p) => p.id === id);
      const held = live ?? read?.shelf.find((p) => p.id === id);
      return held && { title: held.title, go: live && (() => open(id)) };
    },
  };
  return (
    <div class="one-piece">
      <button class="btn one-back" type="button" onClick={back}><span aria-hidden="true">{'←'}</span> Back to the list</button>
      {!read && benchState.value === 'loading' && <p class="meta">Reading…</p>}
      {!read && benchState.value !== 'loading' && (
        <p class="b-quiet b-down" role="alert">
          <span class="unk">couldn't read this project</span>
          <button class="btn sm ghost" type="button" onClick={() => void loadBench()}>Try again</button>
        </p>
      )}
      {read && !shown && <p class="meta" role="status">That piece is not in the project any more.</p>}
      {read && shown && (
        <>
          <article class="piece" data-piece={shown.id} data-family={kind?.family ?? 'unknown'} aria-label={shown.title}>
            <header><span class="ptype"><KindIcon kind={kind} /></span><span class="ptitle">{shown.title}</span></header>
            <div class="pmain"><div><Plan.Provider value={plan}><PieceBody bench={bench} piece={shown} kind={kind} closed /></Plan.Provider></div></div>
          </article>
          {!closed && <p class="meta one-about">What you say here is about this piece.</p>}
          {!closed && (
            <div class="pocket-talk">
              <TalkButton talk={benchTalking} disabled={talkSending.value || talkState.value !== 'ready'} onHeld={setHeld} />
              <TalkLine talk={benchTalking} held={held} />
            </div>
          )}
          <div class="pocket-thread"><PieceTalk thread={read.bench.thread} closed={closed} /></div>
        </>
      )}
    </div>
  );
}
