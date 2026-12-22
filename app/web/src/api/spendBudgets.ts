// The Usage room's budgets: the monthly budget, in USD, the signed-in person's household set for each paid provider.
import { ApiError, answer } from './client';
import type { SpendBudgetRefused, SpendBudgetsResponse } from './types';

/** Sets the household's monthly budget for `provider`, or clears it with null. A 422 answers why it cannot. Same-origin
 * JSON. `GET /api/spend` shows the stored figure as that provider's `estimate`. */
export async function putSpendBudget(provider: string, monthlyUsd: number | null): Promise<SpendBudgetsResponse | SpendBudgetRefused> {
  const where = `PUT /api/spend/budgets/${provider}`;
  const response = await fetch(`/api/spend/budgets/${encodeURIComponent(provider)}`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ monthly_usd: monthlyUsd }),
  });
  if (response.status === 422) {
    const refused = (await response.json()) as SpendBudgetRefused | { detail: unknown };
    if ('reason' in refused) return refused;
    throw new ApiError(422, where);
  }
  return answer(response, 200, where);
}
