// An admin's routes for removing a person of their household and putting them back.
import type { Person, RemovalPreview, RemovedPerson } from './types';

/** Why a removal, its preview or a put-back changed nothing, as the server's error code says. */
export type RemovalRefused = 'admin_only' | 'not_found' | 'yourself' | 'expired';
const REFUSED: readonly string[] = ['admin_only', 'not_found', 'yourself', 'expired'];

// Not `client.ts`: `node --test` cannot load it, and the panel's flow is tested against these calls.
function failed(response: Response, route: string): Error {
  return new Error(`${route}: ${response.status}`);
}

async function answer<B>(response: Response, route: string): Promise<B> {
  if (response.status !== 200) throw failed(response, route);
  return (await response.json()) as B;
}

async function refusal(response: Response, route: string): Promise<RemovalRefused | null> {
  if (response.status !== 403 && response.status !== 404 && response.status !== 409) return null;
  const { code } = (await response.json()) as { code?: unknown };
  if (typeof code === 'string' && REFUSED.includes(code)) return code as RemovalRefused;
  throw failed(response, route);
}

/** What removing `id` would touch, or why it cannot be removed. */
export async function previewRemoval(id: number): Promise<RemovalPreview | RemovalRefused> {
  const route = 'GET /api/people/{id}/removal';
  const response = await fetch(`/api/people/${id}/removal`);
  return (await refusal(response, route)) ?? answer<RemovalPreview>(response, route);
}

/** Removes `id` from the household; null when done, or why not. */
export async function removePerson(id: number): Promise<null | RemovalRefused> {
  const route = 'DELETE /api/people/{id}';
  const response = await fetch(`/api/people/${id}`, { method: 'DELETE' });
  const why = await refusal(response, route);
  if (why === null && response.status !== 204) throw failed(response, route);
  return why;
}

/** Puts removed person `id` back; the person, or why not. */
export async function restorePerson(id: number): Promise<Person | RemovalRefused> {
  const route = 'POST /api/people/{id}/restore';
  const response = await fetch(`/api/people/${id}/restore`, { method: 'POST' });
  return (await refusal(response, route)) ?? answer<Person>(response, route);
}

/** The household's removed people, the latest removed first. */
export async function getRemoved(): Promise<RemovedPerson[]> {
  const route = 'GET /api/people/removed';
  const got = await answer<{ removed_people: RemovedPerson[] }>(await fetch('/api/people/removed'), route);
  return got.removed_people;
}
