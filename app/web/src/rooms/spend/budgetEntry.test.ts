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

test('the field starts from the stored budget, or empty when there is none', () => {
  assert.equal(draftOf(set), '40');
  assert.equal(draftOf(unset), '');
});

test('there is something to save only when the field holds a different figure or clears a stored one', () => {
  assert.equal(changed(set, '40'), false);
  assert.equal(changed(set, '40.00'), false);
  assert.equal(changed(set, '45'), true);
  assert.equal(changed(set, ''), true);
  assert.equal(changed(unset, ''), false);
  assert.equal(changed(unset, '10'), true);
  assert.equal(changed(unset, '-1'), false);
});
