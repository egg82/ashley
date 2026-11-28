// One piece of a bench at phone width, to look at and talk about, never to lay out: the piece as its kind draws it,
// read only, then hold-to-talk and the bench's talk. While it is open every message names it (`model/pointing.ts`).
import { useEffect, useState } from 'preact/hooks';
import { TalkButton, TalkLine } from '../../../speech/TalkButton';
import { benchState, detail, enterBench, leaveBench, loadBench } from '../../workshop/model/bench';
import { loadRules, rules } from '../../workshop/model/benches';
import { looking } from '../../workshop/model/pointing';
import { benchTalking, enterTalk, leaveTalk, talkSending, talkState } from '../../workshop/model/talk';
import { clearMarks } from '../../workshop/pieces/marks';
import { glyphOf, PieceBody } from '../../workshop/pieces/renderers';
import { PieceTalk } from './PieceTalk';

export function OnePiece({ bench, piece, back }: { bench: number; piece: number; back: () => void }) {
  const [held, setHeld] = useState(false);
  useEffect(() => {
    enterBench(bench);
    void loadRules();
    looking.value = piece;
    return () => {
      looking.value = null;
      leaveBench();
      leaveTalk();
      clearMarks();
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
  return (
    <div class="one-piece">
      <button class="btn one-back" type="button" onClick={back}><span aria-hidden="true">{'←'}</span> Back to the list</button>
      {!read && benchState.value === 'loading' && <p class="meta">Reading…</p>}
      {!read && benchState.value !== 'loading' && (
        <p class="b-quiet b-down" role="alert">
          <span class="unk">couldn't read this bench</span>
          <button class="btn sm ghost" type="button" onClick={() => void loadBench()}>Try again</button>
        </p>
      )}
      {read && !shown && <p class="meta" role="status">That piece is not on the bench any more.</p>}
      {read && shown && (
        <>
          <article class="piece" data-piece={shown.id} data-family={kind?.family ?? 'unknown'} aria-label={shown.title}>
            <header><span class="ptype">{glyphOf(kind)}</span><span class="ptitle">{shown.title}</span></header>
            <div class="pmain"><div><PieceBody bench={bench} piece={shown} kind={kind} closed /></div></div>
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
