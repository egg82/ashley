import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { WireReceipts } from '../../api/types';
import { doneLine, hasMore, opens, placeOf } from './receipts.ts';

const none = { headline: 'Sent an email', detail: null, why: null, bench_id: null };
const some = { headline: 'Changed something in the house', detail: 'Changed something in the house (action: light.turn_on)', why: 'You asked for it.', bench_id: null };

test('the done line is the headlines, and nothing when nothing ran', () => {
  const both: WireReceipts = { ran: [some, none], held: [], proposal_id: null, choice_rows: [], changed: [] };
  assert.equal(doneLine(both), 'Done: Changed something in the house, Sent an email');
  assert.equal(doneLine({ ran: [], held: [some], proposal_id: 4, choice_rows: [], changed: [] }), null);
});

test('a note opens only when a receipt has a detail or a reason', () => {
  assert.equal(opens({ ran: [none], held: [], proposal_id: null, choice_rows: [], changed: [] }), false);
  assert.equal(opens({ ran: [none, some], held: [], proposal_id: null, choice_rows: [], changed: [] }), true);
  assert.equal(hasMore({ headline: 'x', detail: null, why: 'because', bench_id: null }), true);
  assert.equal(hasMore(none), false);
});

test('a change on a bench links to that bench, and one elsewhere links nowhere', () => {
  assert.equal(placeOf({ headline: 'Added 3 pieces to Christmas Lights', detail: null, why: null, bench_id: 61 }), '/workshop/61');
  assert.equal(placeOf(none), null);
});
