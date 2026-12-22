// Saving a person's edit of a result as a new version: the request, and what to say when it was not made.
import type { NewVersionRequest } from '../../api/types';
import { newVersion } from '../../api/versions.ts';
import { whyNot } from '../workshop/pieces/why.ts';

const FAILED = "Not saved. It didn't go through; what you typed is still here.";

/** Makes the version of `piece` from `text` under the person's `turn`: the new piece's id (null when the answer named
 * none), or why it was not made. */
export async function saveVersion(bench: number, piece: number, text: NewVersionRequest, turn: number | null): Promise<{ made: number | null } | { why: string }> {
  try {
    const got = await newVersion(bench, piece, text, turn);
    if (got.status === 200 && 'applied' in got) return { made: got.applied.piece_id ?? null };
    return { why: 'refused' in got ? whyNot(got.refused.reason) : FAILED };
  } catch {
    return { why: FAILED };
  }
}
