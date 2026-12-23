// The bench view's caption: the person's last line and, under it, hers in large type with the buttons the chat draws under
// it (`her/Thread.tsx`): the answers it offers, or Agree with the calls it would carry out, and beside the person's agreeing
// line what became of them; a line of hers from before that is marked so. A pressed answer is sent as if typed.
import { person } from '../../session/session';
import { state as voice } from '../../speech/voice';
import { VoiceMark } from '../../speech/VoiceMark';
import { AgreeButton } from '../her/AgreeButton';
import { Choices } from '../her/Choices';
import { LineText } from '../her/Markdown';
import { MissedNote } from '../her/MissedNote';
import { Agreed, Held } from '../her/Receipts';
import { refresh, send, talks, thinking } from './openChat';
import { captionOf } from './stage';
import type { markedOn } from './thisOne';

/** `mark` is the part of the staged model, or the lines of the staged code, that "this one" names, when there is one. */
export function BenchCaption({ mark }: { mark: ReturnType<typeof markedOn> }) {
  const { yours, hers, past, choices } = captionOf(talks.value, thinking.value);
  const name = person.value?.name ?? '';
  return (
    <section class="gb-caption" aria-label="The last lines" aria-live="polite">
      {yours && (
        <div class="gb-yours">
          <p class="gb-who">You</p>
          <div class="gb-mine"><LineText hers={false} text={yours.text} /></div>
          {yours.agreed && <Agreed agreed={yours.agreed} />}
          {yours.missed && <MissedNote missed={yours.missed} />}
        </div>
      )}
      <div class={`gb-hers${past ? ' past' : ''}`}>
        <p class="gb-who">{past ? 'Ashley, before you agreed' : 'Ashley'}</p>
        {hers ? <div class="gb-said"><LineText hers text={hers.text} /></div> : <p class="gb-said quiet">{`Say what you want to work on${name ? `, ${name}` : ''}.`}</p>}
        {voice.value && <VoiceMark turn={voice.value.turn} />}
        {hers && choices.length > 0 && <Choices key={hers.key} labels={choices} answer={(words) => void send(words)} />}
        {hers?.agree !== undefined && (hers.receipts
          ? <Held key={hers.key} receipts={hers.receipts} agree={hers.agree} named={hers.named} readBack={refresh} />
          : <AgreeButton key={hers.key} proposal={hers.agree} readBack={refresh} />)}
        {mark && <p class="gb-this"><span class="gb-this-dot" aria-hidden="true" /><span>This one: <b>{mark.part}</b>{mark.by === 'ashley' ? ', where she pointed' : ', which you marked'}</span></p>}
      </div>
    </section>
  );
}
