// Agree and No thanks in the held receipt beside her answer: one tap carries out or drops what was held, with no model
// asked. What became of each call shows beside the person's line once the conversation is read back; a refusal is said
// here, where the buttons were. `readBack` reads back the room they are drawn in.
import { TapButtons } from '../../components/parts/TapButtons';
import { answers, answerTap, type Tap } from '../../session/answers';

export function AgreeButton({ proposal, readBack }: { proposal: number; readBack: () => Promise<void> }) {
  const said = answers.value.get(proposal);
  const press = async (tap: Tap) => {
    if (await answerTap(proposal, tap)) await readBack();
  };
  return (
    <div class="agree">
      {!said?.settled && <TapButtons working={said?.working ?? null} answer={(tap) => void press(tap)} />}
      {said?.note && <span class={said.alert ? 'm-err' : 'meta'} role={said.alert ? 'alert' : 'status'}>{said.note}</span>}
    </div>
  );
}
