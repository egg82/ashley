// The household's cameras on a project: those that may be put on one, putting one into a chat, what a camera piece shows
// now, and the signalling of a piece's live feed (the camera is the stored piece's; the page never names it). The media
// goes from the camera to the page.
import { ApiError, answer } from './client';
import type { FeedRoutes } from './screenFeed';
import type { paths } from './schema';
import type { ChatDropped } from './types';

const SHOWN = '/api/benches/{bench_id}/pieces/{piece_id}/camera';
export type CameraShown = paths[typeof SHOWN]['get']['responses'][200]['content']['application/json'];
export type HouseCameras = paths['/api/cameras']['get']['responses'][200]['content']['application/json'];
export type HouseCamera = HouseCameras['cameras'][number];

export async function houseCameras(): Promise<HouseCameras> {
  return answer(await fetch('/api/cameras'), 200, 'GET /api/cameras');
}

const post = (path: string, body: object, abort?: AbortSignal) =>
  fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: abort });

/** Puts `camera` into chat `id` as a piece under a turn of its own. */
export async function cameraInChat(id: number, { connection, camera }: HouseCamera): Promise<ChatDropped> {
  return answer(await post(`/api/chats/${id}/cameras`, { connection, camera }), 200, 'POST /api/chats/{chat_id}/cameras');
}

/** What the camera piece shows now; null when there is no such piece. */
export async function pieceCamera(bench: number, piece: number, abort: AbortSignal): Promise<CameraShown | null> {
  const response = await fetch(`/api/benches/${bench}/pieces/${piece}/camera`, { signal: abort });
  return response.status === 404 ? null : answer(response, 200, `GET ${SHOWN}`);
}

/** A camera piece's feed, as `camera/connect.ts` opens one (the screen token it passes is not used here). */
export function pieceFeed(bench: number, piece: number): Pick<FeedRoutes, 'offer' | 'candidate'> {
  const path = `/api/benches/${bench}/pieces/${piece}/camera`;
  return {
    async offer(_, sdp, abort) {
      const response = await post(`${path}/offer`, { offer: sdp }, abort);
      if (response.status !== 200 || response.body === null) throw new ApiError(response.status, `POST ${SHOWN}/offer`);
      return response.body;
    },
    async candidate(_, session, init) {
      const response = await post(`${path}/candidate`, {
        session_id: session, candidate: init.candidate, sdp_mid: init.sdpMid ?? null,
        sdp_m_line_index: init.sdpMLineIndex ?? null, username_fragment: init.usernameFragment ?? null });
      if (response.status !== 204) throw new ApiError(response.status, `POST ${SHOWN}/candidate`);
    },
  };
}
