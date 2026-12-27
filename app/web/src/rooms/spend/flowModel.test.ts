import assert from 'node:assert/strict';
import { test } from 'node:test';
import { NONE, priced, provider, response } from './fixtures.ts';
import { cableKind, flowGraph } from './flowModel.ts';
import { spanOf } from './certainty.ts';

const s = response([
  provider('anthropic', 'Anthropic', {
    brainstorm: { month: priced(10, 40), today: priced(1, 2) },
    chat: { month: priced(20, 1) },
  }),
  provider('gemini', 'Gemini', { chat: { month: priced(5, 0.5, { metered_calls: 4 }) } }),
  provider('wyoming', 'Wyoming', { transcribe: { month: { ...NONE, calls: 7, metered_calls: 7, unpriced_calls: 7 } } }),
  provider('quiet', 'Quiet', { chat: { month: NONE } }),
]);
const name = (t: string) => t.toUpperCase();

test('a task is the sum of the providers that answered it, and keeps its own certainty', () => {
  const g = flowGraph(s, 'month', name);
  const chat = g.tasks.find((t) => t.id === 'chat')!;
  assert.equal(chat.totals.calls, 25);
  assert.equal(chat.span.kind, 'partial');
});

test('cables are solid, solid with a question mark, dashed or dotted by what is known', () => {
  assert.equal(cableKind(spanOf(priced(2, 1))), 'measured');
  assert.equal(cableKind(spanOf(priced(2, 1, { metered_calls: 1 }))), 'partial');
  assert.equal(cableKind(spanOf({ ...NONE, calls: 2, metered_calls: 2, unpriced_calls: 2 })), 'unpriced');
  assert.equal(cableKind(spanOf({ ...NONE, calls: 2 })), 'noUsage');
});
