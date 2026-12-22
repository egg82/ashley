// What the person saved: the list, newest save first, of all their benches or of one.
import { answer } from './client';
import type { SavedList } from './types';

/** The newest `limit` saves, of bench `bench` only when it is given. */
export async function getSaved(limit: number, bench: number | null): Promise<SavedList> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (bench !== null) query.set('bench_id', String(bench));
  return answer(await fetch(`/api/saved?${query}`), 200, 'GET /api/saved');
}
