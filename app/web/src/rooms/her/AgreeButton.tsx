// Agree and No thanks in the held receipt beside her answer: one tap carries out or drops what was held, with no model
// asked. What became of each call shows beside the person's line once the conversation is read back; a refusal is said
// here, where the buttons were. `readBack` reads back the room they are drawn in.
import { TapButtons, type Named } from '../../components/parts/TapButtons';
import { answers, answerTap, type Tap } from '../../session/answers';

/** `named` is passed only where the card above says what would run. */
export function AgreeButton({ proposal, named, readBack }: { proposal: number; named?: Named; readBack: () => Promise<void> }) {
  const said = answers.value.get(proposal);
  const press = async (tap: Tap) => {
    if (await answerTap(proposal, tap)) await readBack();
  };
  return (
    <div class="agree">
      {!said?.settled && <TapButtons named={named} working={said?.working ?? null} answer={(tap) => void press(tap)} />}
      {said?.note && <span class={said.alert ? 'm-err' : 'meta'} role={said.alert ? 'alert' : 'status'}>{said.note}</span>}
    </div>
  );
}
