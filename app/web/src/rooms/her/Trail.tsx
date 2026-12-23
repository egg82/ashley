// The quiet line under her answer that says where she searched.
import type { SearchedSource } from '../../api/types';
import { trailOf } from './trail.ts';

export function Trail({ searched }: { searched: readonly SearchedSource[] }) {
  const { looked, unreached } = trailOf(searched);
  if (looked === null && unreached === null) return null;
  return (
    <p class="receipt receipt-done">
      {[looked, unreached].filter(Boolean).join(' ')}
    </p>
  );
}
