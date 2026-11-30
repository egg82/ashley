// When her line's choices are drawn: from fields alone, never from her words.
import type { Line } from './overlay.ts';

/** The answers `line` offers as buttons: hers, while it is the latest line (`later` false) and she is not thinking. */
export function choicesOn(line: Line, later: boolean, thinking: boolean): readonly string[] {
  if (line.author !== 'ashley' || later || thinking) return [];
  return line.choices ?? [];
}
