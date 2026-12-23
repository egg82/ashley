// What the Find part lists and where following a record goes: pure, so the grouping and each kind's destination are
// checked without a screen.
import type { BenchSummary, FindResults, FoundRecord, PastTurn } from '../../api/types';
import { locale } from '../../household/format.ts';
import type { Destination } from './sources.ts';

type Kind = FoundRecord['kind'];

/** The kinds in the order the list shows them, with the heading each is under. */
export const GROUPS: readonly { kind: Kind; heading: string }[] = [
  { kind: 'memory', heading: 'What she knows' },
  { kind: 'conversation', heading: 'Conversations' },
  { kind: 'workshop', heading: 'Workshop' },
  { kind: 'print', heading: 'Prints' },
  { kind: 'transaction', heading: 'Money' },
];

/** What each source is called in "Couldn't reach the ledger". */
export const SOURCE: Record<Kind, string> = {
  memory: 'what she knows', conversation: 'your conversations', workshop: 'the workshop', print: 'the print library', transaction: 'the ledger',
};

export interface FindGroup {
  kind: Kind;
  heading: string;
  records: FoundRecord[];
}

export interface FindView {
  groups: FindGroup[];
  /** One line per source that could not answer. */
  unreachable: string[];
  /** Every source answered and none had a record. */
  empty: boolean;
}

export function findView(results: FindResults): FindView {
  const groups = GROUPS.map((g) => ({ ...g, records: results.found.filter((r) => r.kind === g.kind) })).filter((g) => g.records.length);
  return {
    groups,
    unreachable: results.unreachable.map((k) => `Couldn't reach ${SOURCE[k]}.`),
    empty: groups.length === 0 && results.unreachable.length === 0,
  };
}

const id = (text: string | undefined): number | null => (text !== undefined && /^\d+$/.test(text) ? Number(text) : null);

/** Where the record lives: a bench or piece in its bench, a fact in the person's card, a turn in its conversation. A
 * print and a ledger transaction have no screen of their own, so they open nowhere. */
export function destinationOf(record: Pick<FoundRecord, 'kind' | 'ref' | 'within'>): Destination {
  switch (record.kind) {
    case 'workshop': {
      const [bench, piece] = record.ref.split('/');
      const b = id(bench);
      return b === null ? { to: 'nowhere', why: 'Nothing opens this one.' } : { to: 'bench', bench: b, piece: id(piece) };
    }
    case 'memory':
      return { to: 'person' };
    case 'conversation': {
      const conversation = id(record.within ?? undefined);
      const turn = id(record.ref);
      return conversation === null || turn === null ? { to: 'nowhere', why: 'Nothing opens this one.' } : { to: 'conversation', conversation, turn };
    }
    case 'print':
      return { to: 'nowhere', why: 'There is no print library screen yet, so this is all of it.' };
    case 'transaction':
      return { to: 'nowhere', why: 'There is no money screen yet, so this is all of it.' };
  }
}

/** Who said a line of a past conversation. */
export const saidBy = (turn: Pick<PastTurn, 'author' | 'speaker'>): string => (turn.author === 'ashley' ? 'Ashley' : turn.speaker ?? 'Someone');

/** The day something was said, learned or dated, in the household's locale, with the year only when it is not this one;
 * null when its source keeps no time. `dated` is a day alone (a transaction's). */
export function day(when: string | null, dated: string | null, now = new Date()): string | null {
  const at = when ?? (dated ? `${dated}T12:00:00` : null);
  if (at === null) return null;
  const d = new Date(at);
  const year = d.getFullYear() === now.getFullYear() ? undefined : 'numeric';
  return d.toLocaleDateString(locale(), { month: 'short', day: 'numeric', year });
}

export const dayOf = (record: FoundRecord): string | null => day(record.when, record.dated);

/** What the box is limited to: nothing, or the benches list. */
export type Scope = 'benches' | null;

/** The chip toggles the benches scope on and off. */
export const toggled = (scope: Scope): Scope => (scope === 'benches' ? null : 'benches');

/** The benches list shows in the benches scope while the box is empty; typed words search as usual in any scope. */
export const showsBenches = (scope: Scope, words: string): boolean => scope === 'benches' && words.trim() === '';

export interface BenchRows {
  open: readonly BenchSummary[];
  closed: readonly BenchSummary[];
}

const byOpened = (a: BenchSummary, b: BenchSummary): number => Date.parse(b.opened_at) - Date.parse(a.opened_at);

/** Every bench, the most recently opened first, the closed ones apart. */
export function benchRows(open: readonly BenchSummary[], closed: readonly BenchSummary[]): BenchRows {
  return { open: [...open].sort(byOpened), closed: [...closed].sort(byOpened) };
}
