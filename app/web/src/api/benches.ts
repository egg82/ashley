// A bench's routes: the list, one bench and its look, opening, closing and reopening, its commands, runs, talk and turn
// undo, and what a workshop allows.
import { answer, postJson, type Ok } from './client';
import type {
  BenchDetail,
  LookPage,
  BenchRequest,
  BenchSummary,
  CommandApplied,
  CommandRefused,
  CommandRequest,
  ChatReply,
  BenchMessage,
  RunApplied,
  RunRequest,
  TurnRefused,
  TurnUndone,
} from './types';

/** A page of the conversations on bench `id`'s thread, closed ones too, newest activity first, after the `before` a page returned. */
export async function getBenchPage(id: number, limit: number, before: string | null): Promise<Ok<'/api/benches/{bench_id}/conversations'>> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (before !== null) query.set('before', before);
  return answer(await fetch(`/api/benches/${id}/conversations?${query}`), 200, 'GET /api/benches/{id}/conversations');
}

/** What a bench allows: the piece kinds, the most pieces and the longest title. */
export async function getWorkshopKinds(): Promise<Ok<'/api/workshop/kinds'>> {
  return answer(await fetch('/api/workshop/kinds'), 200, 'GET /api/workshop/kinds');
}

/** The signed-in person's open benches, the most recently opened first. */
export async function getBenches(): Promise<Ok<'/api/benches'>> {
  return answer(await fetch('/api/benches'), 200, 'GET /api/benches');
}

/** The signed-in person's closed benches, the most recently closed first. */
export async function getClosedBenches(): Promise<Ok<'/api/benches/closed'>> {
  return answer(await fetch('/api/benches/closed'), 200, 'GET /api/benches/closed');
}

/** Opens a new bench; answers it. Same-origin JSON. */
export async function openBench(body: BenchRequest): Promise<BenchSummary> {
  return answer(await postJson('/api/benches', body), 200, 'POST /api/benches');
}

/** Bench `id` as a screen shows it, open or closed. */
export async function getBench(id: number): Promise<BenchDetail> {
  return answer(await fetch(`/api/benches/${id}`), 200, 'GET /api/benches/{id}');
}

/** What a browser pod photographs: the bench, or one piece of it, a token's holder may see (`ashley.looks.links`). */
export async function getLook(token: string): Promise<LookPage> {
  return answer(await fetch(`/api/look/${encodeURIComponent(token)}`), 200, 'GET /api/look/{token}');
}

/** Closes bench `id`: it is put away, kept unchanged and listed among the closed benches. */
export async function closeBench(id: number): Promise<BenchSummary> {
  return answer(await fetch(`/api/benches/${id}/close`, { method: 'POST' }), 200, 'POST /api/benches/{id}/close');
}

/** Reopens closed bench `id` as it was closed. */
export async function reopenBench(id: number): Promise<BenchSummary> {
  return answer(await fetch(`/api/benches/${id}/reopen`, { method: 'POST' }), 200, 'POST /api/benches/{id}/reopen');
}

/** One change to bench `id`. A refusal (409) is an answer, not an error: nothing changed, and `reason` says why. */
export async function applyCommand(id: number, body: CommandRequest): Promise<CommandApplied | CommandRefused> {
  const response = await postJson(`/api/benches/${id}/commands`, body);
  if (response.status === 409) return (await response.json()) as CommandRefused;
  return answer(response, 200, 'POST /api/benches/{id}/commands');
}

/** Runs a code piece of bench `id`; answers once the run has ended, or the bench's refusal (409). Same-origin JSON. */
export async function runPiece(id: number, body: RunRequest): Promise<RunApplied | CommandRefused> {
  const response = await postJson(`/api/benches/${id}/runs`, body);
  if (response.status === 409) return (await response.json()) as CommandRefused;
  return answer(response, 200, 'POST /api/benches/{id}/runs');
}

/** Sends what the person typed on bench `id`'s talk; answers her reply. Same-origin JSON. */
export async function sendOnBench(id: number, body: BenchMessage): Promise<ChatReply> {
  return answer(await postJson(`/api/benches/${id}/messages`, body), 200, 'POST /api/benches/{id}/messages');
}

/** The open conversation on bench `id`'s thread, oldest turn first; empty when none is open. */
export async function getBenchConversation(id: number): Promise<Ok<'/api/benches/{bench_id}/conversation'>> {
  return answer(await fetch(`/api/benches/${id}/conversation`), 200, 'GET /api/benches/{id}/conversation');
}

/** Undoes together her changes of the turn that made command `seq` of bench `id`, or the refusal (409) that undid
 * nothing. Same-origin JSON. */
export async function undoTurn(id: number, seq: number): Promise<TurnUndone | TurnRefused> {
  const response = await postJson(`/api/benches/${id}/undo-turn`, { seq });
  if (response.status === 409) return (await response.json()) as TurnRefused;
  return answer(response, 200, 'POST /api/benches/{id}/undo-turn');
}
