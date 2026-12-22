// Every chat of the person's, newest activity first, as the All chats page reads it: a page at a time as they ask, and the
// newest page again whenever a chat gets a turn, so a chat that moves to the top is listed there once.
import { signal } from '@preact/signals';
import { getClosedBenches } from '../../api/benches';
import { ApiError } from '../../api/client';
import { getChats } from '../../api/chats';
import type { BenchSummary, ChatSummary } from '../../api/types';
import { onBenchChanged, onResync, onThreadTurn } from '../../session/live';
import { load as reloadSession } from '../../session/session';
import { benches, loadBenches } from '../workshop/model/benches';

/** The chats read so far. */
export const listed = signal<readonly ChatSummary[]>([]);
/** `unreachable` only while nothing has been read: a later failure keeps what is listed. */
export const listState = signal<'reading' | 'ready' | 'unreachable'>('reading');
/** Where the next page starts; null when there is nothing more to read. */
export const nextPage = signal<string | null>(null);
export const moreState = signal<'idle' | 'reading' | 'failed'>('idle');
const closed = signal<readonly BenchSummary[]>([]);

export const PAGE = 20;
/** Moves on when the page is opened or left, so an answer to an earlier visit is dropped. */
let visit = 0;

function fail(error: unknown): void {
  if (error instanceof ApiError && error.status === 401) void reloadSession();
}

export async function readNewest(): Promise<void> {
  const here = visit;
  try {
    const page = await getChats(PAGE);
    if (here !== visit) return;
    const fresh = new Set(page.chats.map((c) => c.id));
    const older = page.next === null || listState.value !== 'ready' ? [] : listed.value.filter((c) => !fresh.has(c.id));
    listed.value = [...page.chats, ...older];
    if (!older.length) nextPage.value = page.next;
    listState.value = 'ready';
  } catch (error) {
    fail(error);
    if (here === visit && listState.value !== 'ready') listState.value = 'unreachable';
  }
}

export async function readAgain(): Promise<void> {
  listState.value = 'reading';
  await readNewest();
}

export async function showMore(): Promise<void> {
  const before = nextPage.value;
  if (before === null || moreState.value === 'reading') return;
  const here = visit;
  moreState.value = 'reading';
  try {
    const page = await getChats(PAGE, null, before);
    if (here !== visit) return;
    const held = new Set(listed.value.map((c) => c.id));
    listed.value = [...listed.value, ...page.chats.filter((c) => !held.has(c.id))];
    nextPage.value = page.next;
    moreState.value = 'idle';
  } catch (error) {
    fail(error);
    if (here === visit) moreState.value = 'failed';
  }
}

async function readClosed(): Promise<void> {
  try {
    closed.value = (await getClosedBenches()).benches;
  } catch (error) {
    fail(error);
  }
}

/** The name of the project `chat` is in, open or closed; null for a loose chat, or a project not read. */
export function projectName({ bench_id }: ChatSummary): string | null {
  return [...benches.value, ...closed.value].find((b) => b.id === bench_id)?.title ?? null;
}

/** Reads the list from the top and keeps it current while the page is shown; returns the stop. */
export function watchAllChats(): () => void {
  visit += 1;
  listed.value = [];
  nextPage.value = null;
  moreState.value = 'idle';
  void readAgain();
  const names = () => {
    void loadBenches();
    void readClosed();
  };
  names();
  const off = [
    onThreadTurn((t) => t.startsWith('chat:') && void readNewest()),
    onBenchChanged(names),
    onResync(() => { void readNewest(); names(); }),
  ];
  return () => {
    visit += 1;
    off.forEach((o) => o());
  };
}
