// A controls grid folded to its first few, with the rest behind one tile: pure, so it is tested without a page.
export interface Folded<T> {
  shown: readonly T[];
  /** Whether a "More" tile is drawn: only when folding hides something, or the rest is open and can be folded again. */
  more: boolean;
}

/** `all` folded to `limit`; a list that fits in `limit` has nothing to fold. */
export function foldControls<T>(all: readonly T[], limit: number, open: boolean): Folded<T> {
  if (all.length <= limit) return { shown: all, more: false };
  return { shown: open ? all : all.slice(0, limit - 1), more: true };
}
