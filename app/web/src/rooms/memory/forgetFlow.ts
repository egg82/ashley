// Forgetting every voiceprint takes two steps and cannot be taken back, so the delete is only reachable from the
// asking step. `forget` is `forgetPrints` outside tests.
import { signal } from '@preact/signals';
import type { Outcome } from './memory';

export type ForgetStep = 'idle' | 'asking' | 'busy';

export function forgetFlow(forget: () => Promise<Outcome>) {
  const step = signal<ForgetStep>('idle');
  const failed = signal(false);
  return {
    step,
    failed,
    ask() {
      if (step.value === 'idle') step.value = 'asking';
    },
    keep() {
      if (step.value === 'asking') step.value = 'idle';
    },
    async confirm(): Promise<void> {
      if (step.value !== 'asking') return;
      step.value = 'busy';
      failed.value = (await forget()) !== 'ok';
      step.value = 'idle';
    },
  };
}
