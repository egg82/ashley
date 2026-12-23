// What a project's log lists, from the bench read's latest commands (`recent`, oldest first): each worded by its type,
// newest first, and neighbouring commands of one turn of hers as one entry. Pure.
import type { BenchDetail, LoggedCommand } from '../../api/types';
import { NOT_UNDONE } from '../chat/undoTurn.ts';

/** `recent_commands` of `ashley/workshop/workshop.json`: a read carrying this many may have left older ones out. */
export const RECENT = 50;

/** What a command did: before the piece's title, and alone when it names none. */
type Words = readonly [string, string];

/** Null for a command that changes nothing in the project, which is not listed. */
const WORDS: Record<LoggedCommand['type'], Words | null> = {
  add: ['added', 'added a result'],
  edit: ['edited', 'edited a result'],
  move: ['moved', 'moved a result'],
  remove: ['removed', 'removed a result'],
  run: ['ran', 'ran some code'],
  propose: ['proposed installing', 'proposed an install'],
  install: ['approved installing', 'approved an install'],
  archive: ['archived', 'archived a result'],
  restore: ['restored', 'restored a result'],
  undo: ['took back a change to', 'took back a change'],
  rename: ['renamed', 'renamed the project'],
  link: ['linked', 'linked two results'],
  unlink: ['unlinked', 'unlinked two results'],
  save: ['saved', 'saved a result'],
  unsave: ['unsaved', 'unsaved a result'],
  cue: null,
  point: null,
  surfaced: null,
  tick: ['changed a tick on', 'changed a tick'],
  add_item: ['added an item to', 'added an item'],
};
const UNKNOWN: Words = ['made a change to', 'made a change'];

export interface LogRow {
  seq: number;
  at: string;
  hers: boolean;
  did: string;
  /** The piece's title; null when the command names none. */
  title: string | null;
  /** The piece to go to; null when the command names none or the read no longer carries it. */
  piece: number | null;
  undone: boolean;
  /** The server's next Undo names this command, so it can be taken back on its own. */
  canUndo: boolean;
}

export interface LogEntry {
  rows: LogRow[];
  /** A command of her turn, which `undo-turn` takes; null when this is no turn of hers or nothing here can be undone. */
  turnSeq: number | null;
}

type Read = Pick<BenchDetail, 'recent' | 'pieces' | 'shelf' | 'undo_next' | 'bench'>;

/** The accepted changes of `read.recent` as entries, newest first. A closed project offers no Undo. */
export function logEntries(read: Read): LogEntry[] {
  const open = read.bench.closed_at === null;
  const titles = new Map([...read.pieces, ...read.shelf].map((p) => [p.id, p.title]));
  const entries: (LogEntry & { turn: number | null })[] = [];
  for (let i = read.recent.length - 1; i >= 0; i--) {
    const c = read.recent[i]!;
    const words = WORDS[c.type] === undefined ? UNKNOWN : WORDS[c.type];
    if (c.outcome !== 'accepted' || words === null) continue;
    const found = c.piece_id === null ? undefined : titles.get(c.piece_id);
    const row: LogRow = {
      seq: c.seq,
      at: c.at,
      hers: c.author === 'ashley',
      did: c.piece_id === null ? words[1] : words[0],
      title: c.piece_id === null ? null : (found ?? "a result that's no longer here"),
      piece: found === undefined ? null : c.piece_id,
      undone: c.undone_by !== null,
      canUndo: open && c.seq === read.undo_next,
    };
    const turn = row.hers ? c.by_turn : null;
    let entry = entries[entries.length - 1];
    if (turn === null || entry?.turn !== turn) entries.push((entry = { turn, rows: [], turnSeq: null }));
    entry.rows.push(row);
    if (open && turn !== null && !row.undone && !NOT_UNDONE.has(c.type)) entry.turnSeq = c.seq;
  }
  return entries.map(({ rows, turnSeq }) => ({ rows, turnSeq }));
}

/** Whether older commands may be missing from `recent`. */
export function logFull(recent: readonly LoggedCommand[]): boolean {
  return recent.length >= RECENT;
}
