import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ChatConversationTurn } from '../../api/types';
import { foldOf } from './fold.ts';
import { storedLine } from './overlay.ts';

const stored = { id: 1, author: 'ashley', text: 'hi', at: '2026-11-01T00:00:00Z', brought_up: [], answer_choices: [] };
const turn = (more: object) => storedLine({ ...stored, ...more } as unknown as ChatConversationTurn);

test("a stored turn's figures reach its line and the fold that shows them, and a turn with none has none", () => {
  assert.deepEqual(turn({ unmeasured_figures: ['3 kg'] }).unmeasured, ['3 kg']);
  assert.equal(turn({ unmeasured_figures: [] }).unmeasured, undefined);
  assert.deepEqual(foldOf(null, undefined, undefined, ['3 kg']), { pictures: 0, note: true });
});
