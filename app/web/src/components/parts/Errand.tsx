// An errand's card: the person's words as they said them, what she understood and until when, each check with what it
// did (every step with the actions record's own Undo, quiet checks folded to a count), what waits on the person, and
// where it stands, with a check's question answered by a tap. Only the person it is for can read it. `ErrandCardView` holds no hooks; `Errand` keeps it read.
import type { ComponentChildren } from 'preact';
import { useEffect, useState } from 'preact/hooks';
import type { BroughtUp, ErrandCard, ErrandCheck, ErrandForYou, ErrandQuestion, ErrandStep } from '../../api/types';
import { chatPath } from '../../rooms/chat/chats';
import { moment } from '../../rooms/memory/facts';
import { UNDONE } from '../../rooms/her/board/offers';
import { Choices } from '../../rooms/her/Choices';
import { TapButtons } from './TapButtons';
import { checkRows, footOf, wallClock, type CheckRow } from './errandView';
import type { ActDone, ErrandSource } from './sources';

type Brought = (item: BroughtUp) => ComponentChildren;

/** A button that runs `run` once per press and shows what it came to beside it. */
export function Act({ label, busy, run }: { label: string; busy: string; run: () => Promise<ActDone> }) {
  const [state, setState] = useState<ActDone & { working: boolean }>({ working: false, note: null, alert: false });
  const press = async () => {
    setState({ working: true, note: null, alert: false });
    setState({ working: false, ...(await run()) });
  };
  return (
    <>
      <button class="btn sm ghost" type="button" disabled={state.working} onClick={() => void press()}>
        {state.working ? busy : label}
      </button>
      {state.note && <span class={`e-note${state.alert ? ' alert' : ''}`} role={state.alert ? 'alert' : 'status'}>{state.note}</span>}
    </>
  );
}

// The rows below are plain functions, not components, so the card is one pure tree a test can read without a page.
function step(key: string, s: 'done' | 'doing' | 'you' | 'seen', what: string, body: ComponentChildren) {
  return <li key={key} class="e-step"><span class={`e-s ${s}`}>{what}</span><div class="e-b">{body}</div></li>;
}

function stepsDone(steps: readonly ErrandStep[], source: ErrandSource) {
  return steps.map((done) => step(`s${done.id}`, 'done', 'Done', <>
    <span class="e-t">{done.summary}</span>
    {done.undone && <span class="meta"> · {UNDONE[done.undone.how]}</span>}
    {done.can_undo && <span class="e-acts"><Act label="Undo" busy="Undoing…" run={() => source.undo(done.id)} /></span>}
  </>));
}

function checked(check: ErrandCheck, source: ErrandSource, now: Date, brought: Brought) {
  return [
    step(`c${check.id}`, 'seen', 'Checked', <>
      <span class="meta">{moment(check.at, now)}{check.judged_quiet ? ' · kept quiet' : ''}{check.finding && !check.told ? ' · not told yet' : ''}</span>
      {check.notes && <p class="e-notes">{check.notes}</p>}
      {check.finding && <p class="e-notes">{check.finding}</p>}
      {check.brought_up.length > 0 && <div class="e-brought">{check.brought_up.map((b) => <div key={`${b.kind}:${b.ref}`}>{brought(b)}</div>)}</div>}
    </>),
    ...stepsDone(check.errand_steps, source),
  ];
}

function row(r: CheckRow, i: number, source: ErrandSource, now: Date, brought: Brought) {
  switch (r.row) {
    case 'pruned':
      return step('pruned', 'seen', 'Before', <span class="unk">earlier checks not kept</span>);
    case 'quiet':
      return step(`q${i}`, 'seen', 'Quiet', (
        <details class="e-quiet">
          <summary>{`${r.times.length} quiet ${r.times.length === 1 ? 'check' : 'checks'}`}</summary>
          <p class="meta">{r.times.map((t) => moment(t, now)).join(' · ')}</p>
        </details>
      ));
    case 'next':
      return step('next', 'doing', 'Doing', <span class="e-t">Next check {moment(r.at, now)}</span>);
    case 'check':
      return checked(r.check, source, now, brought);
  }
}

/** What she assumed of the ask, hatched until the person confirms it; once confirmed, plain and saying when. */
function assumed(card: ErrandCard, source: ErrandSource, now: Date) {
  if (card.assumed.length === 0) return null;
  const confirmed = card.assumed_confirmed_at;
  return (
    <div class={`e-assumed${confirmed ? ' confirmed' : ''}`}>
      <span class="label">{confirmed ? 'You confirmed' : 'Unconfirmed'}</span>
      <ul>
        {card.assumed.map((a, i) => <li key={i}><span class="e-guess">“{a.said}” = {a.taken_as}</span></li>)}
      </ul>
      {confirmed ? <span class="meta">{moment(confirmed, now)}</span> : (
        <span class="e-acts">
          <Act label="That's right" busy="Confirming…" run={() => source.confirm(card.id)} />
          <span class="meta">Not quite? Tell her.</span>
        </span>
      )}
    </div>
  );
}

function forYou(ref: string, held: Pick<ErrandForYou, 'id' | 'summary' | 'can_tap' | 'yes_label' | 'no_label'>, source: ErrandSource) {
  const said = source.answers.value.get(held.id);
  return step(`y${held.id}`, 'you', 'For you', <>
    <span class="e-t">{held.summary}</span>
    <span class="e-acts">
      {said?.settled ? null : held.can_tap
        ? <TapButtons named={held} working={said?.working ?? null} answer={(tap) => source.answer(held.id, tap, { ref, summary: held.summary })} />
        : <span class="meta">Reply to her where she asked</span>}
      {said?.note && <span class={`e-note${said.alert ? ' alert' : ''}`} role={said.alert ? 'alert' : 'status'}>{said.note}</span>}
    </span>
  </>);
}

/** What waits on the person, with the lines of this errand answered by a tap since, which the card no longer lists. */
function waitingLines(card: ErrandCard, source: ErrandSource) {
  const ref = `${card.kind}:${card.id}`;
  const gone = [...source.answers.value].flatMap(([id, a]) => (
    a.settled && a.errand?.ref === ref && !card.for_you.some((h) => h.id === id) ? [{ id, summary: a.errand.summary, can_tap: false }] : []));
  return [...card.for_you, ...gone].map((held) => forYou(ref, held, source));
}

function asked(question: ErrandQuestion, source: ErrandSource) {
  return step('ask', 'you', 'For you', <>
    <span class="e-t">{question.text}</span>
    <Choices labels={question.answer_choices} answer={(words) => source.ask(words)} />
  </>);
}

export function ErrandCardView({ card, source, now = new Date(), brought }: { card: ErrandCard; source: ErrandSource; now?: Date; brought: Brought }) {
  const live = card.kind === 'open_errand' ? source.live(`open_errand:${card.id}`) : null;
  const foot = footOf(card, now);
  const toldChat = card.told_in?.chat_id;
  return (
    <section class="e-card" aria-label="Errand">
      <div class="e-head">
        <h2 class="label">{card.kind === 'open_errand' ? 'Errand, ongoing' : 'Errand'}</h2>
        {live !== null && <span class="e-acts"><Act label="Cancel" busy="Cancelling…" run={() => source.cancel(live)} /></span>}
      </div>
      {card.asked_words ? <p class="e-words">“{card.asked_words}”</p> : <p class="e-words-unk"><span class="unk">your words weren't kept</span></p>}
      {card.understood && (
        <p class="e-understood">
          <span class="label">She took it as</span> {card.understood}
          {card.until_local && <span class="meta"> · until {wallClock(card.until_local, now)}</span>}
        </p>
      )}
      {assumed(card, source, now)}
      <ul class="e-steps">
        {checkRows(card, now).map((r, i) => row(r, i, source, now, brought))}
        {stepsDone(card.errand_steps, source)}
        {card.question && asked(card.question, source)}
        {waitingLines(card, source)}
      </ul>
      {foot && (
        <p class="meta e-foot">
          {foot}
          {toldChat != null && <> · <a class="linkish" href={chatPath(toldChat)}>Open the chat</a></>}
        </p>
      )}
    </section>
  );
}

/** The card of the errand `errandRef` names, read again whenever its source says what it shows may have moved. */
export function Errand({ source, errandRef, brought }: { source: ErrandSource; errandRef: string; brought: Brought }) {
  const [read, setRead] = useState<ErrandCard | null | 'failed' | undefined>(undefined);
  const [tries, setTries] = useState(0);
  const moved = source.moved.value;
  useEffect(() => {
    let current = true;
    source.read(errandRef).then((card) => { if (current) setRead(card); }, () => { if (current) setRead('failed'); });
    return () => { current = false; };
  }, [source, errandRef, moved, tries]);
  if (read === undefined) return <p class="meta e-card">Reading…</p>;
  if (read === 'failed') {
    return (
      <p class="e-card e-down" role="alert">
        <span class="unk">couldn't read this errand</span>
        <button class="btn sm ghost" type="button" onClick={() => setTries(tries + 1)}>Try again</button>
      </p>
    );
  }
  if (read === null) return <p class="meta e-card">Not one of your errands, or it's gone.</p>;
  return <ErrandCardView card={read} source={source} brought={brought} />;
}
