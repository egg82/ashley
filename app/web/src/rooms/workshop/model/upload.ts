// Adding files to the open bench, one at a time: each is a piece once the server has judged and kept it. What was
// not taken says why in its outcome, and the others still go.
import { ApiError } from '../../../api/client';
import { uploadFile } from '../../../api/upload';
import { refresh, type Outcome, type UploadWhy } from './bench';
import { unreachable } from './benches';

const BY_STATUS: Record<number, UploadWhy | 'closed'> = { 410: 'closed', 413: 'too_large', 415: 'unsupported', 422: 'empty' };

async function one(bench: number, file: File): Promise<Outcome> {
  try {
    const got = await uploadFile(bench, file);
    if (got.status === 200 && 'applied' in got) return { ok: true, piece: got.applied.piece_id };
    if (got.status === 409 && 'refused' in got) return { ok: false, why: got.refused.reason };
    const why = BY_STATUS[got.status];
    return { ok: false, why: why ?? 'failed' };
  } catch (error) {
    return { ok: false, why: error instanceof ApiError || !unreachable(error) ? 'failed' : 'unreachable' };
  }
}

/** Uploads `files` in turn; answers how each one ended, in order. */
export async function uploadAll(bench: number, files: readonly File[]): Promise<readonly Outcome[]> {
  const outcomes: Outcome[] = [];
  for (const file of files) {
    outcomes.push(await one(bench, file));
    await refresh();
  }
  return outcomes;
}
