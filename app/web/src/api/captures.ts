// What a capture piece shows: its file reduced by the server to one window (the file is the stored piece's; the page never names it).
import { answer, type Ok } from './client';

const SHOWN = '/api/benches/{bench_id}/pieces/{piece_id}/capture';
export type CaptureShown = Ok<typeof SHOWN>;
export type CaptureChannel = CaptureShown['channels'][number];

/** The window `start` to `end` in the unit the last answer told, all of the capture without one, in about `buckets`
 * stretches; null when there is no such piece. Every ask reads the file again from its start. */
export async function getCapture(bench: number, piece: number, window: { start: number; end: number } | null, buckets: number,
  abort: AbortSignal): Promise<CaptureShown | null> {
  const query = new URLSearchParams({ buckets: String(buckets) });
  if (window) {
    query.set('start', String(window.start));
    query.set('end', String(window.end));
  }
  const response = await fetch(`/api/benches/${bench}/pieces/${piece}/capture?${query}`, { signal: abort });
  return response.status === 404 ? null : answer(response, 200, `GET ${SHOWN}`);
}
