// The chat on show at `/chat/<id>`: its title, its conversations' turns as the server stored them, the pieces on its bench,
// and what only this page knows laid over the newest conversation's end (a message on its way, her reply as it landed, a
// message that got no reply), until a read-back has it. Read back whenever the chat's thread gets a turn (so every tab
// open on it shows every reply), when its bench changes, and on coming back to the page; while the live feed is down,
// every `FALLBACK_MS`. Her state goes to `shell/her/state.ts` from here and the stream's room only, and her answer to a
// message said aloud is played from here while this page is shown.
import { computed, effect, signal } from '@preact/signals';
import { getBench } from '../../api/benches';
import { ApiError } from '../../api/client';
import { deleteChat, getChatConversations, getChatSummary, renameChat, sendInChat } from '../../api/chats';
import { chatsVoiceUrl, transcribeChat } from '../../api/speech';
import type { BenchDetail, ChatAttachment, ChatPast, ChatSummary } from '../../api/types';
import { liveUp, onBenchChanged, onResync, onThreadTurn, onTurnFailed } from '../../session/live';
import { load as reloadSession } from '../../session/session';
import { herAsked, herHears, herNoReply, herReplied, herRoomLeft, herSaidLater, herState, herVoicePlaying, herWorking, roomReached } from '../../shell/her/state';
import { talk } from '../../speech/talk';
import { awaitVoice, offer, owns, sounding, stopVoice, voiceRoute } from '../../speech/voice';
import { missedOf } from '../her/chat';
import { stillOn } from '../her/owed';
import { awaiting, failedLine, overlaid, storedLine, type Line } from '../her/overlay';
import { loadRules } from '../workshop/model/benches';
import { loadChats } from './chats';
import { pointingOf, tapped } from './thisOne';

export type Load = 'loading' | 'ready' | 'missing' | 'unreachable' | 'failed';
export const loadState = signal<Load>('loading');
export const summary = signal<ChatSummary | null>(null);
/** The bench the chat works on, as last read; null while it has none. */
export const bench = signal<BenchDetail | null>(null);
export const sending = signal(false);
/** Whether older conversations remain to be read. */
export const hasMore = signal(false);
export const readingMore = signal(false);

export const PAGE = 5;
const FALLBACK_MS = 10000;

/** The newest conversations, newest first, as last read; `older` are those read further back, appended after them. */
const newest = signal<readonly ChatPast[]>([]);
const older = signal<readonly ChatPast[]>([]);
const outgoing = signal<Line | null>(null);
const reply = signal<{ line: Line; held: boolean } | null>(null);
const unanswered = signal<Line | null>(null);

let id = 0;
let reads = 0;
let cursor: string | null = null;
let localKey = 0;
let waiting: { chat: number; text: string; pasted: string | null } | null = null;
let unsubscribe: (() => void)[] = [];
let timer: ReturnType<typeof setTimeout> | undefined;

export interface Talk {
  conversation: number | null;
  at: string;
  lines: readonly Line[];
  /** The pieces her answers put on the bench, by the turn they answered. */
  pieces: ReadonlyMap<number, readonly number[]>;
}

/** The conversations oldest first, each with its turns as lines; the newest has the page's own lines laid over its end. */
export const talks = computed<readonly Talk[]>(() => {
  const all = [...newest.value, ...older.value].reverse();
  const out: Talk[] = all.map((c) => ({
    conversation: c.id,
    at: c.started_at,
    lines: c.turns.map(storedLine),
    pieces: new Map(c.turns.filter((t) => t.piece_ids.length).map((t) => [t.id, t.piece_ids])),
  }));
  const last = out.at(-1) ?? { conversation: null, at: new Date().toISOString(), lines: [], pieces: new Map() };
  const lines = overlaid(last.lines, { failed: unanswered.value, mine: outgoing.value, hers: reply.value });
  return [...out.slice(0, -1), { ...last, lines }];
});

export const thinking = computed(() => awaiting(talks.value.at(-1)?.lines ?? [], sending.value, herState.value === 'thinking'));

/** The pieces of the bench by id, shelved ones too. */
export const piecesById = computed(() => new Map([...(bench.value?.pieces ?? []), ...(bench.value?.shelf ?? [])].map((p) => [p.id, p])));

/** Whether the chat's bench is closed, so it takes no command. */
export const benchClosed = computed(() => (bench.value?.bench.closed_at ?? null) !== null);

function line(author: Line['author'], text: string): Line {
  return { key: `l${localKey++}`, author, text, at: new Date().toISOString() };
}

async function readBench(): Promise<void> {
  const at = summary.value?.bench_id ?? null;
  if (at === null) {
    bench.value = null;
    return;
  }
  void loadRules();
  bench.value = await getBench(at);
}

/** Reads the chat back: its summary, the newest conversations and its bench. A read that a later one overtook changes nothing. */
async function readBack(): Promise<void> {
  const mine = ++reads;
  const [got, page] = await Promise.all([getChatSummary(id), getChatConversations(id, PAGE, null)]);
  if (mine !== reads) return;
  summary.value = got;
  // The newest of hers by id: the page is a window on the newest conversations, so a count of them can fall as one opens.
  const hers = (all: readonly ChatPast[]) => Math.max(0, ...all.flatMap((c) => c.turns).filter((t) => t.author === 'ashley').map((t) => t.id));
  const more = hers(page.talks) > hers(newest.value);
  newest.value = page.talks;
  offer([...page.talks].reverse().flatMap((c) => c.turns));
  if (older.value.length === 0) {
    cursor = page.next;
    hasMore.value = page.next !== null;
  }
  herWorking(stillOn(talks.value.at(-1)?.lines ?? []));
  if (!sending.value) outgoing.value = null;
  if (reply.value && (!reply.value.held || talks.value.at(-1)?.lines.at(-1)?.author === 'ashley')) reply.value = null;
  if (more && loadState.value === 'ready' && !sending.value) herSaidLater(owns());
  await readBench();
}

function refused(error: unknown): Load {
  if (error instanceof ApiError && error.status === 404) return 'missing';
  return missedOf(error) === 'unreachable' ? 'unreachable' : 'failed';
}

/** Reads the chat back, showing that it is loading; the page's first read and "Try again". */
export async function loadChat(): Promise<void> {
  loadState.value = 'loading';
  try {
    await readBack();
    loadState.value = 'ready';
    roomReached(true);
  } catch (error) {
    loadState.value = refused(error);
    roomReached(loadState.value !== 'unreachable');
  }
}

/** Reads back without showing a load; a failure keeps what is shown. */
export async function refresh(): Promise<void> {
  if (loadState.value !== 'ready') return loadChat();
  try {
    await readBack();
    roomReached(true);
  } catch (error) {
    roomReached(missedOf(error) !== 'unreachable');
  }
}

/** Reads the next older conversations in above those shown. */
export async function readFurtherBack(): Promise<void> {
  if (cursor === null || readingMore.value) return;
  readingMore.value = true;
  const here = id;
  try {
    const page = await getChatConversations(id, PAGE, cursor);
    if (here !== id) return;
    older.value = [...older.value, ...page.talks];
    cursor = page.next;
    hasMore.value = page.next !== null;
  } catch (error) {
    missedOf(error);
  } finally {
    readingMore.value = false;
  }
}

/** Sends `text` (already trimmed) and the paste that came with it, shows her reply as it lands, then reads the chat back.
 * Resolves to why the message was not taken, which is never so here. */
export async function send(text: string, pasted: string | null = null, aloud = false): Promise<string | null> {
  const attachment: ChatAttachment | undefined = pasted === null ? undefined : { title: null, text: pasted };
  const mine = { ...line('person', text), attachment };
  const here = id;
  if (aloud) awaitVoice(new Set(talks.value.flatMap((t) => t.lines.flatMap((l) => (l.turn === undefined ? [] : [l.turn])))));
  else stopVoice();
  unanswered.value = null;
  outgoing.value = mine;
  sending.value = true;
  herAsked();
  try {
    const pointing = pointingOf(tapped.value, piecesById.value) ?? {};
    const got = await sendInChat(here, attachment ? { text, attachment, said_aloud: aloud, ...pointing } : { text, said_aloud: aloud, ...pointing });
    if (here !== id) return null;
    reply.value = { line: { ...line('ashley', got.body), follows: got.follows, receipts: got.receipts ?? undefined }, held: got.follows };
    roomReached(true);
    if (got.body) herReplied(owns());
    else herNoReply();
  } catch (error) {
    if (here !== id) return null;
    const missed = missedOf(error);
    unanswered.value = { ...mine, missed };
    outgoing.value = null;
    roomReached(missed !== 'unreachable');
    herNoReply();
  } finally {
    if (here === id) sending.value = false;
  }
  if (here === id) await refresh();
  void loadChats();
  return null;
}

/** Tap to talk on this page: what the person says is sent as if typed. */
export const talking = talk(
  async (audio) => {
    try {
      return await transcribeChat(audio);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) void reloadSession();
      throw error;
    }
  },
  (text, aloud) => void send(text, null, aloud),
  (phase) => herHears(phase === 'listening' ? 'listening' : phase === 'hearing' ? 'transcribing' : null),
);

/** Renames the chat; whether it took. */
export async function rename(title: string): Promise<boolean> {
  try {
    summary.value = await renameChat(id, title);
    void loadChats();
    return true;
  } catch (error) {
    missedOf(error);
    return false;
  }
}

/** Deletes the chat; whether it is gone. */
export async function remove(): Promise<boolean> {
  try {
    await deleteChat(id);
    void loadChats();
    return true;
  } catch (error) {
    missedOf(error);
    return false;
  }
}

function fallback(here: number): void {
  if (!liveUp.value && !document.hidden) void refresh();
  if (here === id) timer = setTimeout(() => fallback(here), FALLBACK_MS);
}

/** Whether chat `chatId`'s page is the one shown. */
export function isShown(chatId: number): boolean {
  return id === chatId;
}

/** Leaves `text` to be sent in chat `chatId` once its page has been read. */
export function sayOnEntering(chatId: number, text: string, pasted: string | null = null): void {
  waiting = { chat: chatId, text, pasted };
}

/** The page is shown for chat `chatId`: read it, then read it back whenever its thread gets a turn, until it is left. */
export function enterChat(chatId: number): void {
  leaveChat();
  id = chatId;
  const thread = `chat:${chatId}`;
  voiceRoute((turn) => chatsVoiceUrl(chatId, turn));
  summary.value = null;
  bench.value = null;
  newest.value = older.value = [];
  cursor = null;
  hasMore.value = false;
  sending.value = false;
  outgoing.value = reply.value = unanswered.value = null;
  const back = () => { if (!document.hidden) void refresh(); };
  document.addEventListener('visibilitychange', back);
  unsubscribe = [
    () => document.removeEventListener('visibilitychange', back),
    onThreadTurn((t) => t === thread && void refresh()),
    onTurnFailed((t, why) => {
      if (t !== thread) return;
      herWorking(false);
      unanswered.value = failedLine(talks.value.at(-1)?.lines ?? [], why);
      reply.value = null;
    }),
    onBenchChanged((b) => b === summary.value?.bench_id && void refresh()),
    onResync(() => void refresh()),
    effect(() => herVoicePlaying(sounding.value)),
  ];
  void loadChat().then(() => {
    if (id !== chatId) return;
    timer = setTimeout(() => fallback(chatId), FALLBACK_MS);
    if (waiting?.chat !== chatId) return;
    const { text, pasted } = waiting;
    waiting = null;
    void send(text, pasted);
  });
}

/** The page is left: stop reading back and playing her voice, and her state stops answering for it. */
export function leaveChat(): void {
  const was = id;
  id = 0;
  clearTimeout(timer);
  unsubscribe.forEach((u) => u());
  unsubscribe = [];
  talking.cancel();
  if (was === 0) return;
  stopVoice();
  herRoomLeft();
}
