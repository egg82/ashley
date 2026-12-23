// One rule a KiCad check found broken: its severity in words, how often, and what on.
import type { CircuitErcRule } from '../../../api/types';

const WORD: Record<string, string> = { error: 'error', warning: 'warning', exclusion: 'excluded' };

export function Rule({ rule }: { rule: CircuitErcRule }) {
  return (
    <li class="mcheck" data-verdict={rule.severity === 'error' ? 'fail' : undefined}>
      <span class="mcheck-v">{WORD[rule.severity] ?? rule.severity}</span>
      <span class="mcheck-name">{rule.rule}</span>
      <span class="mcheck-num num">×{rule.count}</span>
      {rule.found_on.length > 0 && <span class="mcheck-on meta">on {rule.found_on.join('; ')}</span>}
    </li>
  );
}
