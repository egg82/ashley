// What every source keeps that matches some words (`GET /api/find`), apart from `client.ts`, which `answer` comes from.
import { answer } from './client';
import type { FindResults } from './types';

/** The records at once; a source that could not answer is named in `unreachable`, never left out silently. */
export async function getFind(q: string): Promise<FindResults> {
  return answer(await fetch(`/api/find?${new URLSearchParams({ q })}`), 200, 'GET /api/find');
}
