import type { paths } from './schema';
import { answer } from './client';

const ROUTE = '/api/claude/sessions/{session_id}/screen';
export type SessionScreen = paths[typeof ROUTE]['get']['responses'][200]['content']['application/json'];

/** A session and the machine (the label of the person's bridge) it is on; null for the person's default machine. */
export type SessionRef = { id: string; machine: string | null };

/** The end of Claude Code session `session`'s screen, from the person's own bridge; `seen` is the digest of the screen
 *  already shown, so an unchanged one comes back without its text. */
export async function sessionScreen(session: SessionRef, seen: string | null, signal: AbortSignal): Promise<SessionScreen> {
  const query = new URLSearchParams();
  if (seen !== null) query.set('seen', seen);
  if (session.machine !== null) query.set('machine', session.machine);
  const text = query.size === 0 ? '' : `?${query}`;
  return answer(await fetch(`/api/claude/sessions/${encodeURIComponent(session.id)}/screen${text}`, { signal }), 200, `GET ${ROUTE}`);
}

const JOB_ROUTE = '/api/benches/{bench_id}/jobs/{job_id}/screen';

/** A bench job whose session is read: the server finds the session and its machine from the job. */
export type JobRef = { bench: number; job: number };

/** The end of the screen of the session the person's job runs in, `seen` as for `sessionScreen`; null when there is no
 *  session of theirs to show (the job ended, or is not theirs). */
export async function jobScreen({ bench, job }: JobRef, seen: string | null, signal: AbortSignal): Promise<SessionScreen | null> {
  const query = seen === null ? '' : `?seen=${encodeURIComponent(seen)}`;
  const response = await fetch(`/api/benches/${bench}/jobs/${job}/screen${query}`, { signal });
  return response.status === 404 ? null : answer(response, 200, `GET ${JOB_ROUTE}`);
}
