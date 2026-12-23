// The quiet line under her answer that says which of its figures nothing measured.
import { unmeasuredLine } from './unmeasured.ts';

export function Unmeasured({ figures }: { figures: readonly string[] }) {
  return <p class="receipt receipt-done">{unmeasuredLine(figures)}</p>;
}
