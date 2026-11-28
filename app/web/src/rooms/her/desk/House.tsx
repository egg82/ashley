// The Desk's house column: Find, who is home, what needs the person, and the household's lights and scenes, drawn from the
// shared parts over the person's own routes (`session/house.ts`).
import { signal } from '@preact/signals';
import { Controls } from '../../../components/parts/Controls';
import { attentionView } from '../../../components/parts/attentionView';
import { drawPart } from '../../../components/parts/registry';
import { houseAttention } from '../../../session/house';
import { PERSON_SOURCES as SOURCES } from '../../../session/parts';
import { Today } from './Today';

/** Tiles the rail's grid shows before its More tile. */
const CONTROLS_SHOWN = 6;
const controlsOpen = signal(false);
const fold = () => ({ limit: CONTROLS_SHOWN, open: controlsOpen.value, toggle: () => { controlsOpen.value = !controlsOpen.value; } });

export function House() {
  return (
    <div class="house">
      {drawPart('find', SOURCES)}
      {drawPart('home', SOURCES)}
      {drawPart('attention', SOURCES)}
      <Today />
      <Controls source={SOURCES.controls} fold={fold()} />
    </div>
  );
}

/** The house folded to one line: how many things need the person, else clear, else null when some could not be read. */
export function houseSummary(): string | null {
  const view = attentionView(houseAttention.attention.value);
  if (view.needs.length) return `${view.needs.length} need${view.needs.length === 1 ? 's' : ''} you`;
  return view.clear ? 'all clear' : null;
}
