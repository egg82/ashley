// Pins and moves of a screen's pieces: made at the screen itself, and read and undone from the Devices room.
import { answer } from './client';
import type { DevicePins, KioskMove } from './types';

/** Moves a piece of this screen, as someone at it; answers the layout after. A 409 is a refusal: nothing moved. */
export async function moveKioskPiece(body: KioskMove): Promise<unknown> {
  const response = await fetch('/api/kiosk/layout/moves', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  return answer(response, 200, 'POST /api/kiosk/layout/moves');
}

export async function getDevicePins(id: number): Promise<DevicePins> {
  return answer(await fetch(`/api/devices/${id}/pins`), 200, 'GET /api/devices/{device_id}/pins');
}

export async function unpinDevicePiece(id: number, piece: number): Promise<DevicePins> {
  return answer(await fetch(`/api/devices/${id}/pins/${piece}`, { method: 'DELETE' }), 200, 'DELETE /api/devices/{device_id}/pins/{piece_id}');
}
