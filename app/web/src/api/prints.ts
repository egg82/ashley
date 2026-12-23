// Where a print piece's queue entry stands now (the entry is the stored piece's; the page never names it).
import { answer } from './client';
import type { paths } from './schema';

const SHOWN = '/api/benches/{bench_id}/pieces/{piece_id}/print';
export type PrintShown = paths[typeof SHOWN]['get']['responses'][200]['content']['application/json'];

/** What the print piece shows now; null when there is no such piece. */
export async function piecePrint(bench: number, piece: number, abort: AbortSignal): Promise<PrintShown | null> {
  const response = await fetch(`/api/benches/${bench}/pieces/${piece}/print`, { signal: abort });
  return response.status === 404 ? null : answer(response, 200, `GET ${SHOWN}`);
}
