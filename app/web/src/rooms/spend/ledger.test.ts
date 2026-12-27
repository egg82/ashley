import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { SpendBalance } from '../../api/types.ts';
import { NONE, priced, provider, response } from './fixtures.ts';
import { quietOf, shown, usedOf } from './ledger.ts';

test('a row used tokens, characters and audio, or reported nothing', () => {
  assert.deepEqual(usedOf(priced(2, 1, { input_tokens: 1306776, output_tokens: 10, cache_read_tokens: null, cache_write_tokens: 4 })), {
    kind: 'tokens', input: '1,306,776', output: '10', cacheRead: '—', cacheWrite: '4',
  });
  assert.deepEqual(usedOf({ ...NONE, calls: 1, metered_calls: 1, input_tokens: 0, output_tokens: 0, characters: 867 }), { kind: 'media', text: '867 characters' });
  assert.deepEqual(usedOf({ ...NONE, calls: 1, metered_calls: 1, audio_ms: 92_500 }), { kind: 'media', text: '1 min 33 s of audio' });
  assert.deepEqual(usedOf({ ...NONE, calls: 3 }), { kind: 'none' });
  assert.deepEqual(usedOf(NONE), { kind: 'none' });
});

test('a provider with calls, a balance, a budget or a use for one has a section, and any other is named as quiet', () => {
  const balance: SpendBalance = { state: 'read', quota: { unit: 'characters', used: 1, limit: 10, remaining: 9, resets_at: null }, read_at: null, why: null, docs_url: null };
  const listed = [
    provider('r', 'Reads', {}, { balance }),
    provider('b', 'Budget', {}, { estimate: { budget_usd: 5, spent_usd: 0, remaining_usd: 5, unpriced_calls: 0 } }),
    provider('x', 'Busy', { chat: { month: priced(1, 1) } }),
    provider('p', 'Paid', {}, { usable: true }),
  ];
  const quiet = [provider('q', 'Quiet', { chat: { month: NONE } }), provider('l', 'Local', {}, { kind: 'local', usable: true })];
  assert.deepEqual(listed.map((p) => shown(p, 'month')), [true, true, true, true]);
  assert.deepEqual(quietOf(response([...listed, ...quiet]), 'month'), ['Quiet', 'Local']);
});
