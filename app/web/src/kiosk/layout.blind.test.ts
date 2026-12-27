// Contract 17: `validLayout` answers null for anything but a laid-out, well-formed layout, and the layout itself for one.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { validLayout } from './layout.ts';

interface Piece {
  id: number;
  kind: string;
  order: number;
  size: string;
}

const FREE = { pinned: false, pinned_here: false };
const CLOCK: Piece = { id: 1, kind: 'clock', order: 0, size: 'small', ...FREE };
const HOME: Piece = { id: 2, kind: 'home', order: 1, size: 'small', ...FREE };
const CONTROLS: Piece = { id: 3, kind: 'controls', order: 2, size: 'medium', ...FREE };
const CONVERSATION: Piece = { id: 4, kind: 'conversation', order: 3, size: 'full', ...FREE };
const SEED = [CLOCK, HOME, CONTROLS, CONVERSATION];

function layout(pieces: unknown, extra: Record<string, unknown> = {}): unknown {
  return { laid_out: true, seq: 5, placed: pieces, ...extra };
}

test('a well-formed layout is returned with every piece, in order, whatever order they came in', () => {
  const got = validLayout(layout([CONVERSATION, CLOCK, CONTROLS, HOME]));
  assert.equal(got?.seq, 5);
  assert.deepEqual(got?.placed, SEED);
  assert.deepEqual(validLayout(layout([{ ...CONVERSATION, order: 0 }]))?.placed.map((p) => p.id), [4]);
  for (const size of ['small', 'medium', 'large', 'full']) {
    assert.notEqual(validLayout(layout(SEED.map((p) => ({ ...p, size })))), null, size);
  }
});

test('one defect anywhere rejects the whole layout, so a half-drawn one never reads as working', () => {
  const swap = (at: number, change: object) => layout(SEED.map((p, i) => (i === at ? { ...p, ...change } : p)));
  const orders = (...order: unknown[]) => layout(SEED.map((p, i) => ({ ...p, order: order[i] })));
  const without = (field: string) => layout(SEED.map((p, i) => (i === 0 ? Object.fromEntries(Object.entries(p).filter(([k]) => k !== field)) : p)));
  const defects: [string, unknown][] = [
    ['not laid out', layout(SEED, { laid_out: false })], ['no laid_out', layout(SEED, { laid_out: undefined })],
    ['laid_out as text', layout(SEED, { laid_out: 'true' })], ['laid_out as a number', layout(SEED, { laid_out: 1 })],
    ['a seq as text', layout(SEED, { seq: '7' })], ['a seq that is not whole', layout(SEED, { seq: 7.5 })],
    ['a gap', orders(0, 1, 3, 4)], ['a repeat', orders(0, 1, 2, 2)], ['from one', orders(1, 2, 3, 4)], ['from minus one', orders(-1, 0, 1, 2)],
    ['an order that is not whole', orders(0, 1, 2, 1.5)], ['an order as text', orders(0, 1, 2, '3')],
    ['an id twice', swap(2, { id: 1 })], ['an id as text', swap(2, { id: '3' })],
    ...['note', 'person', 'fact', 'errand', 'turn', 'bench', 'Clock', ''].map((kind): [string, unknown] => [`kind ${kind}`, swap(2, { kind })]),
    ...['huge', 'Small', '', 3].map((size): [string, unknown] => [`size ${size}`, swap(0, { size })]),
    ['no conversation', layout([CLOCK, HOME, CONTROLS])], ['no pieces', layout([])],
    ...['id', 'kind', 'order', 'size'].map((field): [string, unknown] => [`no ${field}`, without(field)]),
    ['a null piece', layout([null, HOME, CONTROLS, CONVERSATION])], ['a piece as text', layout(['clock', HOME, CONTROLS, CONVERSATION])],
    ...[undefined, null, 'x', 4, { 0: CLOCK }].map((pieces): [string, unknown] => [`pieces ${pieces}`, layout(pieces)]),
    ...[null, undefined, 5, 'layout', true, [], SEED].map((raw): [string, unknown] => [`raw ${raw}`, raw]),
  ];
  for (const [name, raw] of defects) assert.equal(validLayout(raw), null, name);
});
