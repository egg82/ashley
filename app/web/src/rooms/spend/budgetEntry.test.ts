import assert from 'node:assert/strict';
import { test } from 'node:test';
import { changed, draftOf, entryOf } from './budgetEntry.ts';
import { provider } from './fixtures.ts';

const set = provider('anthropic', 'Anthropic', {}, { estimate: { budget_usd: 40, spent_usd: 5, remaining_usd: 35, unpriced_calls: 0 } });
const unset = provider('openai', 'OpenAI', {});

test('an empty field is no budget, a figure above 0 is one, and anything else is neither', () => {
  assert.deepEqual(entryOf('  '), { kind: 'none' });
  assert.deepEqual(entryOf(' 25.5 '), { kind: 'usd', usd: 25.5 });
  for (const bad of ['0', '-3', 'lots', 'Infinity', '1e999']) assert.deepEqual(entryOf(bad), { kind: 'bad' }, bad);
});

test('the field starts as what is stored, and there is something to save only when it holds a different figure or clears one', () => {
  assert.deepEqual([draftOf(set), draftOf(unset)], ['40', '']);
  for (const [p, text, save] of [
    [set, '40', false], [set, '40.00', false], [set, '45', true], [set, '', true], [unset, '', false], [unset, '10', true], [unset, '-1', false],
  ] as const) assert.equal(changed(p, text), save, `${p.label} ${text}`);
});
