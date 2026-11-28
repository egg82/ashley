// The two connection choices that live on a device: the Discord server and her home channel, picked from what the bot sees,
// and the household's Home Assistant device. All admin's.
import { answer } from './client';
import type { DiscordChoice, DiscordNames, DiscordPick } from './types';

/** Why a change was not made: `admin_only` a 403, `refused` a 409 (not a server and channel the bot sees, or a device that
 * cannot be that), `unavailable` a 503 or no answer, `failed` any other answer. */
export type PickRefusal = 'admin_only' | 'refused' | 'unavailable' | 'failed';

function refusal(status: number, code: unknown): PickRefusal {
  if (status === 503) return 'unavailable';
  if (status === 403 && code === 'admin_only') return 'admin_only';
  return status === 409 ? 'refused' : 'failed';
}

async function refused(response: Response): Promise<PickRefusal> {
  const body = (await response.json().catch(() => ({}))) as { code?: unknown };
  return refusal(response.status, body.code);
}

/** What the household's Discord server device is set to, both null before one is chosen. */
export async function getDiscordChoice(id: number): Promise<DiscordChoice> {
  return answer(await fetch(`/api/connections/${id}/discord`), 200, 'GET /api/connections/{id}/discord');
}

/** The servers the bot is in, read now. A 503 is Discord not answering, never an empty list. */
export async function getDiscordServers(id: number): Promise<DiscordNames> {
  return answer(await fetch(`/api/connections/${id}/discord/servers`), 200, 'GET /api/connections/{id}/discord/servers');
}

/** The text channels of `server`, read now. */
export async function getDiscordChannels(id: number, server: string): Promise<DiscordNames> {
  const response = await fetch(`/api/connections/${id}/discord/channels?${new URLSearchParams({ server })}`);
  return answer(response, 200, 'GET /api/connections/{id}/discord/channels');
}

export async function putDiscord(id: number, body: DiscordPick): Promise<DiscordChoice | PickRefusal> {
  const response = await fetch(`/api/connections/${id}/discord`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  return response.status === 200 ? ((await response.json()) as DiscordChoice) : refused(response);
}

/** Makes household device `deviceId` its Home Assistant. */
export async function putHouseDevice(id: number, deviceId: number): Promise<'ok' | PickRefusal> {
  const response = await fetch(`/api/connections/${id}/house-device`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ device_id: deviceId }),
  });
  return response.status === 200 ? 'ok' : refused(response);
}
