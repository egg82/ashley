import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ChatConversationTurn } from '../../api/types';
import { foldOf } from './fold.ts';
import { storedLine } from './overlay.ts';
import { unmeasuredLine } from './unmeasured.ts';

const stored = { id: 1, author: 'ashley', text: 'hi', at: '2026-11-01T00:00:00Z', brought_up: [], answer_choices: [] };
const turn = (more: object) => storedLine({ ...stored, ...more } as unknown as ChatConversationTurn);

test('one figure is its own line, as she wrote it', () => {
  assert.equal(unmeasuredLine(['500 to 650 feet']), 'Not measured: 500 to 650 feet.');
});

test('several are listed', () => {
  assert.equal(unmeasuredLine(['240 \u00b0C', '80 \u00b0C']), 'Not measured: 240 \u00b0C and 80 \u00b0C.');
  assert.equal(unmeasuredLine(['5 m (16 ft)', '2 hours', '3 kg']), 'Not measured: 5 m (16 ft), 2 hours and 3 kg.');
});

test("a stored turn's figures reach its line, and a turn with none has none", () => {
  assert.deepEqual(turn({ unmeasured_figures: ['3 kg'] }).unmeasured, ['3 kg']);
  assert.equal(turn({ unmeasured_figures: [] }).unmeasured, undefined);
});

test('a turn from a build before the field still loads', () => {
  assert.equal(turn({}).unmeasured, undefined);
});

test('the line folds away with the detail', () => {
  assert.deepEqual(foldOf(null, undefined, undefined, ['3 kg']), { pictures: 0, note: true });
});
