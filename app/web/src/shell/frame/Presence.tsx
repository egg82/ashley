// Her presence pill: her state in a word, or where she is working when she is away from this page (`her/moves.ts`).
import { elsewhere } from '../her/moves';
import { herState, herWord } from '../her/state';
import { said } from '../her/FollowHer';

export function Presence() {
  const to = elsewhere.value;
  const away = to?.kind === 'working';
  return (
    <span class={`pill presence ${herState.value}`} role="status">
      <span class="dot" aria-hidden="true" />
      {away ? said(to) : `Ashley · ${herWord.value}`}
    </span>
  );
}
