// The people routes: the signed-in person's household's people, granting or revoking admin, adding a person, and the
// sign-ins waiting to be let in.
import { ApiError, answer } from './client';
import type { MapRequest, PeopleResponse, Person, WaitingSignin } from './types';

/** Why a grant or revoke changed nothing, as the server's error code says. */
export type AdminRefused = 'admin_only' | 'last_admin' | 'admins_from_provider' | 'not_found';
const REFUSED: readonly string[] = ['admin_only', 'last_admin', 'admins_from_provider', 'not_found'];

function refusal(code: unknown): code is AdminRefused {
  return typeof code === 'string' && REFUSED.includes(code);
}

/** The household's people, and who decides who is an admin. */
export async function getPeople(): Promise<PeopleResponse> {
  return answer(await fetch('/api/people'), 200, 'GET /api/people');
}

/** Makes `id` an admin or not; the person as they are now, or why nothing changed. Same-origin JSON. */
export async function putAdmin(id: number, admin: boolean): Promise<Person | AdminRefused> {
  const route = 'PUT /api/people/{id}/admin';
  const response = await fetch(`/api/people/${id}/admin`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ admin }),
  });
  if (response.status === 403 || response.status === 404 || response.status === 409) {
    const body = (await response.json()) as { code?: unknown };
    if (refusal(body.code)) return body.code;
    throw new ApiError(response.status, route);
  }
  return answer(response, 200, route);
}

/** Why an admin's change was refused: `admin_only` for a member; `not_found` when no sign-in waits under that id, or the person is not here. */
export type WaitingRefused = 'admin_only' | 'not_found';

function postJson(path: string, method: string, body: unknown): Promise<Response> {
  return fetch(path, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
}

async function refusedOr<B>(response: Response, ok: number, route: string): Promise<B | WaitingRefused> {
  if (response.status === 403 || response.status === 404) {
    const body = (await response.json()) as { code?: unknown };
    if (body.code === 'admin_only' || body.code === 'not_found') return body.code;
    throw new ApiError(response.status, route);
  }
  if (response.status !== ok) throw new ApiError(response.status, route);
  return ok === 204 ? (null as B) : ((await response.json()) as B);
}

/** Adds a person to the household; the person, or `admin_only`. */
export async function addPerson(name: string): Promise<Person | WaitingRefused> {
  return refusedOr(await postJson('/api/people', 'POST', { name }), 201, 'POST /api/people');
}

/** The sign-ins waiting to be let in, newest try first; the dismissed ones too when an admin asks. */
export async function getWaiting(includeDismissed: boolean): Promise<WaitingSignin[]> {
  const query = includeDismissed ? '?include_dismissed=true' : '';
  const got = await answer<{ signins: WaitingSignin[] }>(await fetch(`/api/signins/waiting${query}`), 200, 'GET /api/signins/waiting');
  return got.signins;
}

/** Lets waiting sign-in `id` in as an existing person or a new one; the person it now signs in as, or why not. */
export async function mapWaiting(id: string, who: MapRequest): Promise<Person | WaitingRefused> {
  return refusedOr(await postJson(`/api/signins/waiting/${id}/map`, 'POST', who), 200, 'POST /api/signins/waiting/{id}/map');
}

/** Says waiting sign-in `id` is not the household's, or brings it back; null when done, or why not. */
export async function putDismissed(id: string, dismissed: boolean): Promise<null | WaitingRefused> {
  return refusedOr(await postJson(`/api/signins/waiting/${id}/dismissed`, 'PUT', { dismissed }), 204,
    'PUT /api/signins/waiting/{id}/dismissed');
}

/** Deletes every voiceprint of another person of the household, an admin's; how many went, or why not. */
export async function forgetVoiceOf(id: number): Promise<{ deleted: number } | WaitingRefused> {
  return refusedOr(await fetch(`/api/memory/voice/${id}`, { method: 'DELETE' }), 200, 'DELETE /api/memory/voice/{id}');
}

/** Maps a Discord user id to another person of the household, an admin's; null when done, or why not. */
export async function mapDiscord(id: number, discordId: string): Promise<null | WaitingRefused | 'taken'> {
  const route = 'POST /api/accounts/discord/{id}';
  const response = await postJson(`/api/accounts/discord/${id}`, 'POST', { discord_id: discordId });
  if (response.status === 409) return 'taken';
  return refusedOr(response, 204, route);
}
