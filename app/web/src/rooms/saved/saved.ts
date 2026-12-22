// What the person kept, for the Saved panel: each save with the newest version's title, kind, versions and options (read from
// its bench) and the chat the server says draws that version. Saving and unsaving a result is a command on its bench.
import { signal } from '@preact/signals';
import { applyCommand, getBench } from '../../api/benches';
import { ApiError } from '../../api/client';
import { getChats } from '../../api/chats';
import { getSaved } from '../../api/saved';
import type { PieceKind, SavedList, SavedPiece } from '../../api/types';
import { offersFor, type Offers } from '../chat/offers';
import { onBenchChanged, onResync } from '../../session/live';
import { load as reloadSession } from '../../session/session';
import { loadRules, rules } from '../workshop/model/benches';
import { chainOf, type Version } from './row';
import { thumbOf, type Thumb } from './thumb';

export interface Kept {
  save: SavedPiece;
  title: string;
  kind: string;
  /** The newest version's kind in the rules, undefined for one they don't list. */
  of: PieceKind | undefined;
  thumb: Thumb;
  /** The newest version's number, and every version of it, the last made first. */
  number: number;
  versions: readonly Version[];
  /** What can be done to the newest version from here. */
  offers: Offers;
  /** The chat that draws the newest version; for a bench that is no project, its own chat when none draws it; else null. */
  chat: number | null;
}

/** The saves in scope as last read, and whether a read has landed yet. */
export const kept = signal<readonly Kept[]>([]);
export const read = signal(false);
/** The panel is folded to a thin edge on a wide screen. */
export const folded = signal(false);
/** The panel is open as a sheet, on a phone. */
export const sheet = signal(false);

const LIMIT = 50;

async function chatOn(bench: number): Promise<number | null> {
  return (await getChats(1, String(bench))).chats[0]?.id ?? null;
}

async function resolve(saves: SavedList['saved']): Promise<readonly Kept[]> {
  const benches = [...new Set(saves.map((s) => s.bench_id))];
  const details = await Promise.all(benches.map(getBench));
  // A bench that is no project has no page of its own to fall back on.
  const own = new Map(await Promise.all(details.flatMap((d, i) => (d.bench.bench_listed || !saves.some((s) => s.bench_id === benches[i] && s.chat_id === null)
    ? [] : [chatOn(benches[i]!).then((chat) => [benches[i]!, chat] as const)]))));
  return saves.flatMap((save) => {
    const detail = details[benches.indexOf(save.bench_id)]!;
    const piece = detail.pieces.concat(detail.shelf).find((p) => p.id === save.newest_id);
    if (!piece) return [];
    const of = rules.value?.kinds.find((k) => k.name === piece.kind);
    return [{
      save, title: piece.title, kind: of?.label ?? piece.kind, of, thumb: thumbOf(piece, of), chat: save.chat_id ?? own.get(save.bench_id) ?? null,
      number: piece.version_number, versions: chainOf(piece, detail.pieces, detail.shelf), offers: offersFor(piece, detail, false),
    }];
  });
}

let reads = 0;
let scope: number | null | 'none' = null;

/** Reads the saves of `bench` (every bench's when null; none at all for `'none'`, a chat with no bench yet) again; a failure keeps what is held. */
export async function loadKept(bench: number | null | 'none'): Promise<void> {
  const mine = ++reads;
  try {
    const got = bench === 'none' ? [] : await resolveFrom(bench);
    if (mine !== reads) return;
    kept.value = got;
    read.value = true;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) void reloadSession();
  }
}

async function resolveFrom(bench: number | null): Promise<readonly Kept[]> {
  if (rules.value === null) await loadRules();
  return resolve((await getSaved(LIMIT, bench)).saved);
}

/** Keeps `kept` current for `bench` while the panel shows; returns the stop. */
export function watchKept(bench: number | null | 'none'): () => void {
  read.value = false;
  scope = bench;
  void loadKept(bench);
  const off = [onBenchChanged(() => void loadKept(bench)), onResync(() => void loadKept(bench))];
  return () => off.forEach((o) => o());
}

/** Reads the saves the panel shows again. */
export function rereadKept(): Promise<void> {
  return loadKept(scope);
}

/** Saves (or unsaves) piece `piece` of `bench`; whether it now is as asked. The panel reads again; the caller reads the bench. */
export async function setSaved(bench: number, piece: number, on: boolean): Promise<boolean> {
  try {
    const got = await applyCommand(bench, { type: on ? 'save' : 'unsave', piece_id: piece });
    void loadKept(scope);
    return !('reason' in got) || got.reason === (on ? 'already_saved' : 'not_saved');
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) void reloadSession();
    return false;
  }
}
