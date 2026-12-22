// What the monthly budget field holds: nothing (no budget), a figure above 0, or something that is neither.
import type { SpendProvider } from '../../api/types';

export type BudgetEntry = { kind: 'none' } | { kind: 'usd'; usd: number } | { kind: 'bad' };

export function entryOf(text: string): BudgetEntry {
  const t = text.trim();
  if (t === '') return { kind: 'none' };
  const usd = Number(t);
  return Number.isFinite(usd) && usd > 0 ? { kind: 'usd', usd } : { kind: 'bad' };
}

/** The field's text for the stored budget: its figure, or empty when there is none. */
export function draftOf(p: SpendProvider): string {
  return p.estimate ? String(p.estimate.budget_usd) : '';
}

/** Whether `text` is a figure, or empty, that differs from what is stored, so there is something to save. */
export function changed(p: SpendProvider, text: string): boolean {
  const e = entryOf(text);
  if (e.kind === 'bad') return false;
  const stored = p.estimate?.budget_usd ?? null;
  return (e.kind === 'none' ? null : e.usd) !== stored;
}
