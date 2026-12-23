import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ChatConversationTurn } from '../../api/types';
import { choicesOn } from './choicesView.ts';
import { storedLine, type Line } from './overlay.ts';

const at = '2026-11-29T12:00:00Z';
const asks: Line = { key: 't2', author: 'ashley', text: 'Tue 4:30 or Thu 9:00?', at, turn: 2, choices: ['Tue 4:30', 'Thu 9:00'] };

test('a stored turn of hers carries the choices she offered, and one offering none carries none', () => {
  const turn: ChatConversationTurn = {
    id: 2, author: 'ashley', text: 'Tue 4:30 or Thu 9:00?', at, follows: false, continued_on: null, attachment: null, runs: [],
    looks: [], working: false, agree: null, voiced: false, piece_ids: [], brought_up: [], searched: [], answer_choices: ['Tue 4:30', 'Thu 9:00'], unmeasured_figures: [],
  };
  assert.deepEqual(storedLine(turn).choices, ['Tue 4:30', 'Thu 9:00']);
  assert.equal(storedLine({ ...turn, answer_choices: [] }).choices, undefined);
});

test('her latest line offers its choices', () => {
  assert.deepEqual(choicesOn(asks, false, false), ['Tue 4:30', 'Thu 9:00']);
});

test('once a later line exists, or while she is thinking, her line offers none', () => {
  assert.deepEqual(choicesOn(asks, true, false), []);
  assert.deepEqual(choicesOn(asks, false, true), []);
});

test("a person's line never offers choices, and her line without any offers none", () => {
  assert.deepEqual(choicesOn({ ...asks, author: 'person' }, false, false), []);
  assert.deepEqual(choicesOn({ ...asks, choices: undefined }, false, false), []);
});
