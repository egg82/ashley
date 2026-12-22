// Taking back the whole of one of her turns on a bench.
import { answer, postJson } from './client';
import type { TurnRefused, TurnUndone } from './types';

/** Undoes together her changes of the turn that made command `seq` of bench `id`, or the refusal (409) that undid
 * nothing. Same-origin JSON. */
export async function undoTurn(id: number, seq: number): Promise<TurnUndone | TurnRefused> {
  const response = await postJson(`/api/benches/${id}/undo-turn`, { seq });
  if (response.status === 409) return (await response.json()) as TurnRefused;
  return answer(response, 200, 'POST /api/benches/{id}/undo-turn');
}
