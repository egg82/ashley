import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchDetail, PastConversation } from '../../api/types';
import { citedPlace, readCited, type CitedPlace } from './citedView.ts';
import type { CitedSource } from './sources.ts';

const NOW = new Date('2026-12-23T12:00:00');
const PAST = { id: 3, lines: [{ id: 30, author: 'person', speaker: 'Alana', text: 'the key is under the pot', at: '2026-12-02T12:00:00' }] } as unknown as PastConversation;
const BENCH = {
  bench: { id: 4, title: 'Shed light', opened_at: '2026-11-05T12:00:00' },
  pieces: [{ id: 9, title: 'Wiring notes', changed_at: '2026-12-01T12:00:00' }],
  shelf: [{ id: 10, title: 'Old sketch', changed_at: '2026-11-06T12:00:00' }],
} as unknown as BenchDetail;

const source = (fail?: number): CitedSource => {
  const read = <T>(value: T) => (fail === undefined ? Promise.resolve(value) : Promise.reject(Object.assign(new Error('no'), { status: fail })));
  return { conversation: () => read(PAST), bench: () => read(BENCH), openBench: () => {} };
};

const turn = (ref: string) => citedPlace('turn', ref)!;
const bench = (ref: string) => citedPlace('bench', ref)!;

test('a cited ref is followed where the same Find result would be', () => {
  assert.deepEqual(citedPlace('turn', '3/30'), { to: 'conversation', conversation: 3, turn: 30 });
  assert.deepEqual(citedPlace('bench', '4'), { to: 'bench', bench: 4, piece: null });
  assert.deepEqual(citedPlace('bench', '4/9'), { to: 'bench', bench: 4, piece: 9 });
  assert.equal(citedPlace('turn', '30'), null);
  assert.equal(citedPlace('bench', 'x'), null);
});

test('a turn, a bench, a piece and a shelved piece are read into their words and day', async () => {
  const read = (place: CitedPlace) => readCited(source(), place, NOW);
  assert.deepEqual(await read(turn('3/30')), { what: 'From a conversation', words: 'the key is under the pot', from: 'Alana', day: 'Dec 2' });
  assert.deepEqual(await read(bench('4')), { what: 'A bench', words: 'Shed light', from: null, day: 'Nov 5' });
  assert.deepEqual(await read(bench('4/9')), { what: 'A piece on a bench', words: 'Wiring notes', from: 'Shed light', day: 'Dec 1' });
  assert.equal(((await read(bench('4/10'))) as { words: string }).words, 'Old sketch');
});

test('a record that is not there or not the person\'s is gone, and a read that failed is not', async () => {
  for (const place of [turn('3/31'), bench('4/99')]) assert.equal(await readCited(source(), place, NOW), 'gone');
  for (const place of [turn('3/30'), bench('4/9')]) {
    assert.equal(await readCited(source(404), place, NOW), 'gone');
    assert.equal(await readCited(source(503), place, NOW), 'failed');
  }
});
