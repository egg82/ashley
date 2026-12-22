// A bench's reading order. Pure.
import type { BenchPiece } from '../../../api/types';

/** The pieces in their order. */
export function ordered(pieces: readonly BenchPiece[]): BenchPiece[] {
  return [...pieces].sort((a, b) => a.placement.order - b.placement.order);
}
