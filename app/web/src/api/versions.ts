// A piece's next version: a new piece of its kind with the typed title and body, linked to the old one, which stays as it was.
import type { CommandApplied, CommandRefused, NewVersionRequest } from './types';

/** How making a version ended: the new piece (200), the bench's refusal (409), or the status otherwise. */
export type Versioned = { status: 200; applied: CommandApplied } | { status: 409; refused: CommandRefused } | { status: number };

/** Makes the next version of `piece` on bench `bench`; `turn` is the person's own turn it belongs to, drawn under it. */
export async function newVersion(bench: number, piece: number, body: NewVersionRequest, turn: number | null): Promise<Versioned> {
  const query = turn === null ? '' : `?turn_id=${turn}`;
  const response = await fetch(`/api/benches/${bench}/pieces/${piece}/versions${query}`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  if (response.status === 200) return { status: 200, applied: (await response.json()) as CommandApplied };
  if (response.status === 409) return { status: 409, refused: (await response.json()) as CommandRefused };
  return { status: response.status };
}
