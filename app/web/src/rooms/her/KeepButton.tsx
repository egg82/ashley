import { outcomes } from './remember';

/** Asks her to remember the line; shown while it may be asked. */
export function KeepButton({ remember }: { remember: () => void }) {
  return (
    <button class="keep" type="button" onClick={remember}>
      Remember
    </button>
  );
}

/** What came of asking her to remember turn `turn`, in words, once asked. */
export function KeepNote({ turn }: { turn: number }) {
  const outcome = outcomes.value.get(turn);
  if (!outcome) return null;
  return <span class={`keep-note${outcome.failed ? ' failed' : ''}`} role={outcome.failed ? 'alert' : 'status'}>{outcome.text}</span>;
}
