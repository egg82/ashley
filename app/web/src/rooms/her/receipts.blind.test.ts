import assert from 'node:assert/strict';
import { test } from 'node:test';
import { card, note, receipt, wire } from './receiptsBlindSupport.ts';

const lamp = receipt('Changed something in the house', 'Changed something in the house (action: light.turn_on)', 'You asked for it.');
const held1 = receipt('Changed something in the house', 'Changed something in the house (action: light.turn_on, entity: light.porch)', 'It is not in what you said.');
const held2 = receipt('Moved an email to a folder', 'Moved an email to a folder (folder: archive, subject: a whole subject line)');

test('there is no done note when nothing was done, or when the turn has no receipts', () => {
  assert.equal(note(wire([], [held1], 3)), null);
  assert.equal(note(null), null);
  assert.equal(note(undefined), null);
});

test('the Agree card shows every held call whole, in order and uncut', () => {
  const long = receipt('Moved an email to a folder', `Moved an email to a folder (subject: ${'x'.repeat(4000)})`);
  assert.deepEqual(card(wire([lamp], [held1, held2, long], 7), 7)?.items, [held1, held2, long]);
});

test("the Agree sends the turn's own agree, never the snapshot's proposal, and is not offered without one", () => {
  assert.deepEqual(card(wire([], [held1], 7), 9), { items: [held1], agreeable: true, proposal: 9 });
  assert.deepEqual(card(wire([], [held1], 7), undefined), { items: [held1], agreeable: false, proposal: undefined });
});
