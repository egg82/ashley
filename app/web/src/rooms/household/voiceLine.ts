// What the voice choice offers and says, for each way the provider's list was read. A voice is shown by name only.
import type { HouseholdVoice } from '../../api/types.ts';

const CAME_WITH = 'the voice she came with';

/** The select's value for the stored choice: empty is the shipped voice. */
export function chosenValue(v: HouseholdVoice): string {
  const id = v.chosen_voice?.voice_id;
  return id === undefined || id === v.shipped_voice?.voice_id ? '' : id;
}

/** Whether a list that was read no longer offers the chosen voice. */
function gone(v: HouseholdVoice): boolean {
  const value = chosenValue(v);
  return v.listing === 'listed' && value !== '' && !v.voices.some((o) => o.voice_id === value);
}

/** The options: the shipped voice, then the provider's, and the chosen one even when the list does not hold it. */
export function voiceOptions(v: HouseholdVoice): { value: string; label: string }[] {
  const shipped = v.shipped_voice ? `${v.shipped_voice.name}, ${CAME_WITH}` : 'The voice she came with';
  const offered = v.voices.map((o) => ({ value: o.voice_id, label: o.name }));
  const value = chosenValue(v);
  if (value && !offered.some((o) => o.value === value)) {
    const name = v.chosen_voice!.name;
    offered.unshift({ value, label: gone(v) ? `${name} (no longer offered)` : name });
  }
  return [{ value: '', label: shipped }, ...offered];
}

/** What the page says under the choice. */
export function voiceNote(v: HouseholdVoice): string {
  const name = chosenValue(v) ? v.chosen_voice!.name : null;
  if (v.listing === 'unwired') {
    const none = 'No speech provider has a key, so there are no voices to choose from.';
    return name ? `${none} ${name} is kept for when one does.` : none;
  }
  if (v.listing === 'unreadable') {
    return `Couldn't read the provider's voices just now. ${name ? `${name} is still her voice.` : `She still has ${CAME_WITH}.`}`;
  }
  if (gone(v)) return `The speech provider no longer offers ${name}. If it can't be spoken, you'll hear ${CAME_WITH}.`;
  return "These are the speech provider's stock voices.";
}
