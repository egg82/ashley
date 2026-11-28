// Changing the household's devices: add one, revoke one, set a satellite, say a screen takes touch controls.
import { answer } from './client';
import type { AddDeviceRequest, AddedDevice, ListedDevice, SatelliteRequest, SatelliteSettings } from './types';

/** Why a change was not made, from the server's error code; `invalid` a 422, `unavailable` a 503, `failed` any other answer. */
export type Refusal = 'admin_only' | 'refused' | 'not_found' | 'invalid' | 'unavailable' | 'failed';

async function refusal(response: Response): Promise<Refusal> {
  if (response.status === 503) return 'unavailable';
  if (response.status === 422) return 'invalid';
  if (![403, 404, 409].includes(response.status)) return 'failed';
  const code = ((await response.json().catch(() => ({}))) as { code?: unknown }).code;
  return code === 'admin_only' || code === 'refused' || code === 'not_found' ? code : 'failed';
}

const json = (method: string, body: unknown): RequestInit => ({ method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });

/** Signs a new device in; its token is in the answer and nowhere else. */
export async function addDevice(body: AddDeviceRequest): Promise<AddedDevice | Refusal> {
  const response = await fetch('/api/devices', json('POST', body));
  return response.status === 201 ? ((await response.json()) as AddedDevice) : refusal(response);
}

/** Revokes device `id`, an admin's change. */
export async function revokeDevice(id: number): Promise<'ok' | Refusal> {
  const response = await fetch(`/api/devices/${id}`, { method: 'DELETE' });
  return response.status === 204 ? 'ok' : refusal(response);
}

/** Where device `id` is reached and where its reply plays; an admin's read, so a member's is a thrown 403. */
export async function getSatellite(id: number): Promise<SatelliteSettings> {
  return answer(await fetch(`/api/devices/${id}/satellite`), 200, 'GET /api/devices/{device_id}/satellite');
}

export async function putSatellite(id: number, body: SatelliteRequest): Promise<SatelliteSettings | Refusal> {
  const response = await fetch(`/api/devices/${id}/satellite`, json('PUT', body));
  return response.status === 200 ? ((await response.json()) as SatelliteSettings) : refusal(response);
}

/** Says whether text screen `id` shows touch controls; the device as it is now. */
export async function putTakesControls(id: number, takes: boolean): Promise<ListedDevice | Refusal> {
  const response = await fetch(`/api/devices/${id}/takes-controls`, json('PUT', { takes }));
  return response.status === 200 ? ((await response.json()) as ListedDevice) : refusal(response);
}
