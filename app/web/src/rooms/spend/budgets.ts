// The Usage room's budget writes: which provider's is saving and what the last change said.
import { signal } from '@preact/signals';
import { putSpendBudget } from '../../api/spendBudgets';
import type { SpendBudgetRefused } from '../../api/types';
import { loadSpend } from './spend';

export type BudgetSaid = 'saved' | 'cleared' | SpendBudgetRefused['reason'] | 'failed';

export const budgetSaving = signal<string | null>(null);
export const budgetSaid = signal<{ provider: string; said: BudgetSaid } | null>(null);

/** Sets or clears the household's monthly budget for `provider`, then reads the ledger again so the estimate follows. */
export async function setBudget(provider: string, monthlyUsd: number | null): Promise<void> {
  budgetSaving.value = provider;
  try {
    const got = await putSpendBudget(provider, monthlyUsd);
    if ('reason' in got) {
      budgetSaid.value = { provider, said: got.reason };
    } else {
      await loadSpend();
      budgetSaid.value = { provider, said: monthlyUsd === null ? 'cleared' : 'saved' };
    }
  } catch {
    budgetSaid.value = { provider, said: 'failed' };
  } finally {
    budgetSaving.value = null;
  }
}
