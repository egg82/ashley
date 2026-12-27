import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { MemoryFact } from '../../api/types';
import { personView } from './personView.ts';

const NOW = Date.parse('2026-11-27T12:00:00Z');
const daysAgo = (d: number) => new Date(NOW - d * 86_400_000).toISOString();

function fact(id: number, kind: MemoryFact['kind'], ago: number, household = false): MemoryFact {
  return {
    id, kind, text: `fact ${id}`, valid_from: daysAgo(ago), about: household ? null : { id: 1, name: 'Maya' },
    owner: household ? null : { id: 1, name: 'Maya' }, visibility: 'shared',
  } as unknown as MemoryFact;
}

const ids = (list: MemoryFact[]) => list.map((f) => f.id);

test("a fact about no one from someone else is the household's, never listed as the reader's", () => {
  const left = { ...fact(1, 'home', 30, true), owner: { id: 9, name: 'Sam' } } as MemoryFact;
  const own = { ...fact(2, 'home', 30, true), owner: { id: 1, name: 'Maya' } } as MemoryFact;
  const view = personView([left, own], NOW, 1);
  assert.deepEqual([ids(view.household), ids(view.yours)], [[1], [2]]);
});
