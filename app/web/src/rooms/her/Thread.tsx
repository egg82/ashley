// The conversation's lines, oldest first: the person's on the right in blue, hers on the left in brass, each with
// who and when. A line of theirs she gave no reply to says why; while she works on one, a line of hers says so. A
// stored line can be kept with its "Remember" action, which says what came of it beside it. What her tools
// brought up hangs under her words as cards, folded to chips once a later line exists. Her latest line's choices are
// buttons that answer for the person, where the shell can send. Whoever draws the thread hands it its `sources`; what
// only one signed-in person may see or do is drawn where they say `signedIn`, and is absent otherwise.
import { Fragment, type ComponentChildren } from 'preact';
import type { PartSources } from '../../components/parts/registry';
import { moment } from '../memory/facts';
import type { Line } from './chat';
import { HouseholdLine } from './HouseholdLine';
import { KeepButton, KeepNote } from './KeepButton';
import { LineText } from './Markdown';
import { continuedLabel } from './overlay';
import { Paste } from './Paste';
import { Fold } from './Fold';
import { RunDetails } from './RunDetails';
import { AgreeButton } from './AgreeButton';
import { Agreed, Changed, Held } from './Receipts';
import { Facts } from './Facts';
import { Brought } from './Brought';
import { Trail } from './Trail';
import { Unmeasured } from './Unmeasured';
import { Choices } from './Choices';
import { MissedNote } from './MissedNote';
import { choicesOn } from './choicesView';
import { canKeep, keep } from './remember';
import { VoiceMark } from '../../speech/VoiceMark';

/** Where the rest of her reply was said: a quiet link line the page words itself, never a line of hers. */
function ContinuedOn({ bench, title, turn }: { bench: number; title: string; turn: number | undefined }) {
  return (
    <p class="receipt receipt-done" id={turn === undefined ? undefined : `turn-${turn}`}>
      <a class="continued" href={`/project/${bench}`}><span aria-hidden="true">{'\u2192'}</span> {continuedLabel(title)}</a>
    </p>
  );
}

function Said({ line, name, conversation, later, offered, answer, readBack, sources, foldAfterS }: {
  sources: PartSources; foldAfterS?: number; line: Line; name: string; conversation: number | null; later: boolean; offered: readonly string[]; answer?: (words: string) => void;
  readBack: () => Promise<void>;
}) {
  const hers = line.author === 'ashley';
  const own = sources.signedIn === true;
  const turn = line.turn;
  const keepable = conversation !== null && turn !== undefined;
  const remember = () => {
    if (keepable && canKeep(turn)) void keep(conversation, turn);
  };
  if (line.continuedOn !== undefined) return own ? <ContinuedOn bench={line.continuedOn} title={line.text} turn={turn} /> : null;
  return (
    <div id={turn === undefined ? undefined : `turn-${turn}`} class={`m ${hers ? 'her' : 'you'}${line.missed ? ' missed' : ''}`}>
      {hers ? <span class="her-gap" /> : <span class="who you sm" aria-hidden="true">{name.slice(0, 1)}</span>}
      <div>
        <div class={`meta${hers ? ' her-meta' : ''}`}>
          {hers ? 'Ashley' : name} · {moment(line.at)}
          {keepable && canKeep(turn) && <KeepButton remember={remember} />}
          {keepable && <KeepNote turn={turn} />}
        </div>
        <LineText hers={hers} text={line.text} links={own} />
        {hers && turn !== undefined && <VoiceMark turn={turn} />}
        {hers && line.receipts && <Changed receipts={line.receipts} links={own} />}
        {own && hers && line.receipts && <Held receipts={line.receipts} agree={line.agree} named={line.named} readBack={readBack} />}
        {own && hers && line.receipts && <Facts receipts={line.receipts} />}
        {hers && line.broughtUp && <Brought items={line.broughtUp} sources={sources} folded={later} foldAfterS={foldAfterS} />}
        {own && hers && line.searched && !later && <Trail searched={line.searched} />}
        {own && hers && line.unmeasured && !later && <Unmeasured figures={line.unmeasured} />}
        {answer && offered.length > 0 && <Choices labels={offered} answer={answer} />}
        {own && hers && !line.receipts && line.agree !== undefined && <AgreeButton proposal={line.agree} readBack={readBack} />}
        {own && !hers && line.agreed && <Agreed agreed={line.agreed} />}
        {line.attachment && <Paste attachment={line.attachment} />}
        {line.runs?.map((r) => <RunDetails key={r.id} run={r} />)}
        {hers && <Fold receipts={line.receipts} looks={own ? line.looks : undefined} searched={own && later ? line.searched : undefined} unmeasured={own && later ? line.unmeasured : undefined} />}
        {line.missed && <MissedNote missed={line.missed} />}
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
 * draws what hangs below a line, a chat's results under the turn that made them. `readBack` reads the room these lines are
 * of again, which Agree does once it has been taken or refused. */
export function Thread({ lines, name, thinking, conversation, answer, under, readBack, sources, foldAfterS }: {
  sources: PartSources;
  /** The seconds after which a card beside her words folds, where the screen folds them by age. */
  foldAfterS?: number;
  lines: readonly Line[]; name: string; thinking: boolean; conversation: number | null; answer?: (words: string) => void;
  readBack: () => Promise<void>;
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
              offered={choicesOn(l, i < lines.length - 1, thinking)} answer={answer} readBack={readBack} sources={sources} foldAfterS={foldAfterS} />
            {under?.(l)}
          </Fragment>
        ))}
      {thinking && <Thinking />}
    </>
  );
}
