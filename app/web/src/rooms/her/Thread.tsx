// The conversation's lines, oldest first: the person's on the right in blue, hers on the left in brass, each with
// who and when. A line of theirs she gave no reply to says why; while she works on one, a line of hers says so. A
// stored line can be kept with its "Remember" action, which says what came of it beside it. What her tools
// brought up hangs under her words as cards, folded to chips once a later line exists. Her latest line's choices are
// buttons that answer for the person, where the shell can send.
import { Fragment, type ComponentChildren } from 'preact';
import { moment } from '../memory/facts';
import type { Line, Missed } from './chat';
import { HouseholdLine } from './HouseholdLine';
import { KeepButton, KeepNote } from './KeepButton';
import { LineText } from './Markdown';
import { Paste } from './Paste';
import { Fold } from './Fold';
import { RunDetails } from './RunDetails';
import { AgreeButton } from './AgreeButton';
import { Agreed, Changed, Held } from './Receipts';
import { Facts } from './Facts';
import { Brought } from './Brought';
import { Choices } from './Choices';
import { choicesOn } from './choicesView';
import { canKeep, keep } from './remember';
import { VoiceMark } from '../../speech/VoiceMark';

const MISSED: Record<Missed, string> = {
  refused: 'She declined to answer that.',
  unreachable: "Can't reach Ashley, so she didn't get that. Try sending it again.",
  failed: "That didn't send. Try sending it again.",
  stalled: "She didn't finish that one. Try sending it again.",
  retrying: "She couldn't finish that and is trying again.",
  unfinished: "She couldn't finish that. Ask again if you still want it.",
  too_big: 'That was too big to do in one go. Try asking for a smaller part.',
};

/** Missed states that are a status, not a failed send: a quiet line beside the message, as a receipt is. */
const STATUS: ReadonlySet<Missed> = new Set<Missed>(['retrying', 'unfinished', 'too_big']);

/** Where the rest of her reply was said: a quiet link line the page words itself, never a line of hers. */
function ContinuedOn({ bench, title, turn }: { bench: number; title: string; turn: number | undefined }) {
  return (
    <p class="receipt receipt-done" id={turn === undefined ? undefined : `turn-${turn}`}>
      <a class="continued" href={`/project/${bench}`}><span aria-hidden="true">{'\u2192'}</span> Continued in project {'\u201C'}{title}{'\u201D'}</a>
    </p>
  );
}

function Said({ line, name, conversation, later, offered, answer }: {
  line: Line; name: string; conversation: number | null; later: boolean; offered: readonly string[]; answer?: (words: string) => void;
}) {
  const hers = line.author === 'ashley';
  const turn = line.turn;
  const keepable = conversation !== null && turn !== undefined;
  const remember = () => {
    if (keepable && canKeep(turn)) void keep(conversation, turn);
  };
  if (line.continuedOn !== undefined) return <ContinuedOn bench={line.continuedOn} title={line.text} turn={turn} />;
  return (
    <div id={turn === undefined ? undefined : `turn-${turn}`} class={`m ${hers ? 'her' : 'you'}${line.missed ? ' missed' : ''}`}>
      {hers ? <span class="her-gap" /> : <span class="who you sm" aria-hidden="true">{name.slice(0, 1)}</span>}
      <div>
        <div class={`meta${hers ? ' her-meta' : ''}`}>
          {hers ? 'Ashley' : name} · {moment(line.at)}
          {keepable && canKeep(turn) && <KeepButton remember={remember} />}
          {keepable && <KeepNote turn={turn} />}
        </div>
        <LineText hers={hers} text={line.text} />
        {hers && turn !== undefined && <VoiceMark turn={turn} />}
        {hers && line.receipts && <Changed receipts={line.receipts} />}
        {hers && line.receipts && <Held receipts={line.receipts} agree={line.agree} />}
        {hers && line.receipts && <Facts receipts={line.receipts} />}
        {hers && line.broughtUp && <Brought items={line.broughtUp} folded={later} />}
        {answer && offered.length > 0 && <Choices labels={offered} answer={answer} />}
        {hers && !line.receipts && line.agree !== undefined && <AgreeButton proposal={line.agree} />}
        {!hers && line.agreed && <Agreed agreed={line.agreed} />}
        {line.attachment && <Paste attachment={line.attachment} />}
        {line.runs?.map((r) => <RunDetails key={r.id} run={r} />)}
        {hers && <Fold receipts={line.receipts} looks={line.looks} />}
        {line.missed && (STATUS.has(line.missed)
          ? <p class="receipt receipt-done" role="status">{MISSED[line.missed]}</p>
          : <div class="m-err" role="alert">{MISSED[line.missed]}</div>)}
      </div>
    </div>
  );
}

function Thinking() {
  return (
    <div class="m her thinking" aria-label="Ashley is thinking">
      <span class="her-gap" />
      <div>
        <div class="meta her-meta">Ashley</div>
        <p class="dots" aria-hidden="true"><i /><i /><i /></p>
      </div>
    </div>
  );
}

/** `conversation` is the open conversation the lines are of, which a stored line is remembered from; null when none.
 * `answer` sends a tapped choice as the person's message on this thread; without it no choices are drawn. `under`
 * draws what hangs below a line, a chat's results under the turn that made them. */
export function Thread({ lines, name, thinking, conversation, answer, under }: {
  lines: readonly Line[]; name: string; thinking: boolean; conversation: number | null; answer?: (words: string) => void;
  under?: (line: Line) => ComponentChildren;
}) {
  if (!lines.length && !thinking) return null;
  return (
    <>
      {lines.map((l, i) => l.author === 'household'
        ? <HouseholdLine key={l.key} id={l.turn} text={l.text} at={l.at} />
        : (
          <Fragment key={l.key}>
            <Said line={l} name={name} conversation={conversation} later={i < lines.length - 1}
              offered={choicesOn(l, i < lines.length - 1, thinking)} answer={answer} />
            {under?.(l)}
          </Fragment>
        ))}
      {thinking && <Thinking />}
    </>
  );
}
