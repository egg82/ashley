// The turns the live feed reported that are not over, by token, as a page believes them: what she is doing in each, and
// when to stop believing it (a turn's end can be lost with the server that ran it). A page reads them through `has` and
// `top`, and orders them against what it knows itself: each page keeps its own order.
import { signal } from '@preact/signals';

export type Doing = 'listening' | 'thinking' | 'speaking';

export interface LiveTurns {
  /** The feed says she is `state` in `turn`, believed for `atMostMs` at most; `idle` ends that turn. */
  hear(turn: string, state: Doing | 'idle', atMostMs: number): void;
  /** The feed dropped or may have missed something: no turn it reported is believed any more. */
  lost(): void;
  /** Whether any turn is in `state`. */
  has(state: Doing): boolean;
  /** What she is doing across the turns: speaking over thinking over listening, `idle` when none is going. */
  top(): Doing | 'idle';
}

export function liveTurns(): LiveTurns {
  const turns = signal<ReadonlyMap<string, { state: Doing; timer: ReturnType<typeof setTimeout> }>>(new Map());

  function hear(turn: string, state: Doing | 'idle', atMostMs: number): void {
    const next = new Map(turns.value);
    clearTimeout(next.get(turn)?.timer);
    next.delete(turn);
    if (state !== 'idle') next.set(turn, { state, timer: setTimeout(() => hear(turn, 'idle', 0), atMostMs) });
    turns.value = next;
  }

  function has(state: Doing): boolean {
    for (const turn of turns.value.values()) if (turn.state === state) return true;
    return false;
  }

  return {
    hear,
    has,
    lost() {
      turns.value.forEach((t) => clearTimeout(t.timer));
      turns.value = new Map();
    },
    top() {
      for (const doing of ['speaking', 'thinking', 'listening'] as const) if (has(doing)) return doing;
      return 'idle';
    },
  };
}
