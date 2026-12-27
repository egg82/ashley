import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ChatConversationTurn, WireAgreed } from '../../api/types';
import { storedLine } from './overlay.ts';
import { copy } from './receiptCopy.ts';
import { agreedLines, outcomeLine } from './receipts.ts';

const agreed: WireAgreed = {
  interrupted: false,
  carried: [
    { summary: 'Turn on the hall lamp', status: 'ran' },
    { summary: 'Open the garage door', status: 'failed' },
    { summary: 'Label a message: Bills', status: 'ran' },
    { summary: 'Move a message', status: 'not_run' },
  ],
};

test('what came of each held call is said as it was, and an interrupted run names no call', () => {
  assert.deepEqual(agreedLines(agreed), [
    `${copy.done}: Turn on the hall lamp, Label a message: Bills`,
    `${copy.failed}: Open the garage door`,
    `${copy.notRun}: Move a message`,
  ]);
  const carried = (...statuses: ('ran' | 'failed' | 'declined')[]) => ({ interrupted: false, carried: statuses.map((status, i) => ({ summary: `Thing ${i}`, status })) });
  assert.deepEqual(agreedLines(carried('declined')), [`${copy.dropped}: Thing 0`]);
  for (const [came, said] of [
    [carried('declined', 'declined'), copy.dropped], [carried('ran'), copy.done], [carried('failed'), copy.failed],
    [carried('ran', 'failed'), `${copy.done}: Thing 0 \u00b7 ${copy.failed}: Thing 1`],
    [{ interrupted: true, carried: [] }, copy.interrupted],
  ] as [WireAgreed, string][]) assert.equal(outcomeLine(came), said);
  assert.deepEqual(agreedLines({ interrupted: true, carried: [] }), [copy.interrupted]);
});

test("the person's agreeing turn carries its outcome to the line it shows, and every other turn carries none", () => {
  const turn: ChatConversationTurn = {
    id: 7, author: 'person', text: 'Agreed.', at: '2026-11-09T12:00:00Z', follows: false, continued_on: null,
    attachment: null, runs: [], looks: [], working: false, agree: null, voiced: false, agreed, piece_ids: [], brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [],
  };
  assert.deepEqual(storedLine(turn).agreed, agreed);
  assert.equal(storedLine({ ...turn, agreed: null }).agreed, undefined);
  assert.equal(storedLine({ ...turn, agreed: undefined }).agreed, undefined);
});
