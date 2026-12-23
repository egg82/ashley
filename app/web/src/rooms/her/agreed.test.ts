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

test('beside an Agree, each outcome some call had is one line of its summaries, in a fixed order', () => {
  assert.deepEqual(agreedLines(agreed), [
    `${copy.done}: Turn on the hall lamp, Label a message: Bills`,
    `${copy.failed}: Open the garage door`,
    `${copy.notRun}: Move a message`,
  ]);
  assert.deepEqual(agreedLines({ interrupted: false, carried: [{ summary: 'Open the garage door', status: 'failed' }] }),
    [`${copy.failed}: Open the garage door`]);
});

test('an interrupted run is its own line and names no call', () => {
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

test('a no reads as dropped, and a row says one word unless the calls came to different things', () => {
  const carried = (...statuses: ('ran' | 'failed' | 'declined')[]) => ({ interrupted: false, carried: statuses.map((status, i) => ({ summary: `Thing ${i}`, status })) });
  assert.deepEqual(agreedLines(carried('declined')), ['Dropped: Thing 0']);
  assert.equal(outcomeLine(carried('declined', 'declined')), 'Dropped');
  assert.equal(outcomeLine(carried('ran')), 'Done');
  assert.equal(outcomeLine(carried('failed')), "Didn't work");
  assert.equal(outcomeLine(carried('ran', 'failed')), "Done: Thing 0 \u00b7 Didn't work: Thing 1");
  assert.equal(outcomeLine({ interrupted: true, carried: [] }), copy.interrupted);
});
