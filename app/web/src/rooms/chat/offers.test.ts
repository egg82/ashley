import assert from 'node:assert/strict';
import { test } from 'node:test';
import { undoOf } from './offers.ts';

test('Undo names the seq of the reply, and there is none after a refusal or an Undo', () => {
  const archive = { type: 'archive', piece_id: 2 } as const;
  assert.deepEqual(undoOf(archive, { seq: 17, piece_id: 2 }), { type: 'undo', seq: 17 });
  assert.equal(undoOf(archive, { code: 'refused', reason: 'required', seq: 17, detail: '' }), null);
  assert.equal(undoOf({ type: 'undo', seq: 17 }, { seq: 18, piece_id: 2 }), null);
});
