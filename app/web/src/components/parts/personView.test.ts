import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { MemoryFact } from '../../api/types';
import { kindsOf, ofKind, personView, printsOldestFirst } from './personView.ts';

const NOW = Date.parse('2026-11-27T12:00:00Z');
const daysAgo = (d: number) => new Date(NOW - d * 86_400_000).toISOString();

function fact(id: number, kind: MemoryFact['kind'], ago: number, household = false): MemoryFact {
  return {
    id, kind, text: `fact ${id}`, valid_from: daysAgo(ago), about: household ? null : { id: 1, name: 'Maya' },
    owner: household ? null : { id: 1, name: 'Maya' }, visibility: 'shared',
  } as unknown as MemoryFact;
}

const ids = (list: MemoryFact[]) => list.map((f) => f.id);

test('what is new this week leads, newest first, and is not listed again below', () => {
  const view = personView([fact(1, 'plan', 20), fact(2, 'routine', 6), fact(3, 'routine', 1), fact(4, 'plan', 8)], NOW, 1);
  assert.deepEqual(ids(view.fresh), [3, 2]);
  assert.deepEqual(ids(view.yours).sort(), [1, 4]);
});

test('seven days is the edge: just inside is new, just outside is not', () => {
  const view = personView([fact(1, 'plan', 6.99), fact(2, 'plan', 7.01)], NOW, 1);
  assert.deepEqual(ids(view.fresh), [1]);
  assert.deepEqual(ids(view.yours), [2]);
});

test('the rest of theirs is grouped by kind, the newest first within a kind', () => {
  const view = personView([fact(1, 'health', 30), fact(2, 'preference', 40), fact(3, 'preference', 20), fact(4, 'routine', 25)], NOW, 1);
  assert.deepEqual(ids(view.yours), [3, 2, 4, 1]);
});

test("the household's facts are their own group, new ones first, and never in theirs", () => {
  const view = personView([fact(1, 'home', 30, true), fact(2, 'home', 2, true), fact(3, 'plan', 3)], NOW, 1);
  assert.deepEqual(ids(view.household), [2, 1]);
  assert.deepEqual(ids(view.fresh), [3]);
  assert.deepEqual(view.yours, []);
});

test('voiceprints list oldest first without disturbing the read', () => {
  const read = [{ device: 'Kitchen', enrolled_at: daysAgo(1) }, { device: 'Den', enrolled_at: daysAgo(9) }];
  assert.deepEqual(printsOldestFirst(read).map((p) => p.device), ['Den', 'Kitchen']);
  assert.equal(read[0]?.device, 'Kitchen');
});

test('a kind keeps only the facts whose kind field is it, in every group; no kind keeps all', () => {
  const facts = [fact(1, 'plan', 1), fact(2, 'routine', 30), fact(3, 'plan', 30), fact(4, 'plan', 2, true), fact(5, 'home', 2, true)];
  const view = personView(facts, NOW, 1, 'plan');
  assert.deepEqual([ids(view.fresh), ids(view.yours), ids(view.household)], [[1], [3], [4]]);
  const all = personView(facts, NOW, 1, null);
  assert.equal(all.fresh.length + all.yours.length + all.household.length, facts.length);
  assert.equal(ofKind(facts, null).length, facts.length);
});

test('the chips offer only the kinds present, in the room order, each with its count', () => {
  const facts = [fact(1, 'routine', 1), fact(2, 'preference', 1), fact(3, 'routine', 2)];
  assert.deepEqual(kindsOf(facts), [{ kind: 'preference', count: 1 }, { kind: 'routine', count: 2 }]);
  assert.deepEqual(kindsOf([]), []);
});

test("a fact about no one from someone else is the household's, never listed as the reader's", () => {
  const left = { ...fact(1, 'home', 30, true), owner: { id: 9, name: 'Sam' } } as MemoryFact;
  const own = { ...fact(2, 'home', 30, true), owner: { id: 1, name: 'Maya' } } as MemoryFact;
  const view = personView([left, own], NOW, 1);
  assert.deepEqual([ids(view.household), ids(view.yours)], [[1], [2]]);
});
