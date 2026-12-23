// What the work list holds: the signed-in person's open errands and benches as last read, and whether they could be
// read. The shell watches it while signed in (her mark counts what waits); her room reads it again on entering, and it
// is read again whenever something it lists may have moved: a turn on their thread (an
// ask is made or answered there), a change to one of their benches (a job's piece included), or the feed (re)opening.
// An errand's own checks and a one-shot errand's source answering publish no event, so those show on the next of these.
import { computed, signal } from '@preact/signals';
import { ApiError, getWork } from '../api/client';
import type { WorkItem } from '../api/types';
import { forgetAnswers } from './answers';
import { onBenchChanged, onResync, onThreadTurn } from './live';
import { load as reloadSession } from './session';

export type WorkState = 'loading' | 'ready' | 'unreachable' | 'failed';

export const work = signal<WorkItem[]>([]);
export const workState = signal<WorkState>('loading');
/** How many of the person's own rows are in the Waiting on you lane, as the board last read them. */
export const waitingOn = computed(() => work.value.filter((i) => i.lane === 'waiting').length);

let reading = 0;

export async function loadWork(): Promise<void> {
  const mine = ++reading;
  try {
    const items = (await getWork()).entries;
    if (mine !== reading) return;
    work.value = items;
    workState.value = 'ready';
  } catch (error) {
    if (mine !== reading) return;
    if (error instanceof ApiError && error.status === 401) void reloadSession();
    workState.value = error instanceof ApiError && error.status !== 503 ? 'failed' : 'unreachable';
  }
}

/** Reads the list now and again on each cue above; returns the unsubscribe. The shell starts it once per sign-in. */
export function watchWork(): () => void {
  void loadWork();
  const off = [onThreadTurn(() => void loadWork()), onBenchChanged(() => void loadWork()), onResync(() => void loadWork())];
  return () => {
    off.forEach((o) => o());
    forgetAnswers();
  };
}
