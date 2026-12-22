import assert from 'node:assert/strict';
import { test } from 'node:test';
import { linesAbout, offersFor, undoOf } from './offers.ts';

type Bench = Parameters<typeof offersFor>[1];
type Piece = Parameters<typeof offersFor>[0];

const piece = (id: number, order: number, extra: object = {}) => (
  { id, placement: { order }, file: null, version_of: null, ...extra }) as unknown as Piece;
const [first, second, shelved] = [piece(1, 0), piece(2, 1), piece(3, 0)];
const link = { from_id: 2, kind: 'part_of', to_id: 1 };
const bench = (closed_at: string | null = null) => (
  { bench: { closed_at }, pieces: [second, first], shelf: [shelved], links: [link] }) as unknown as Bench;

test('a piece on the layout takes every change, and Move earlier sends the place before its own', () => {
  const got = offersFor(second, bench(), true);
  assert.deepEqual([got.edit, got.archive, got.remove, got.restore, got.earlier], [true, true, true, false, 0]);
  assert.deepEqual(got.targets.map((p) => p.id), [1]);
  assert.deepEqual(got.links, [link]);
});

test('the first piece cannot move earlier, and only a typed kind takes an edit', () => {
  const got = offersFor(first, bench(), false);
  assert.equal(got.earlier, null);
  assert.equal(got.edit, false);
  assert.equal(got.archive, true);
});

test('an archived piece takes Restore and no other change', () => {
  const got = offersFor(shelved, bench(), true);
  assert.deepEqual([got.restore, got.edit, got.archive, got.remove, got.earlier], [true, false, false, false, null]);
  assert.deepEqual([got.targets.length, got.links.length], [0, 0]);
});

test('a closed bench takes no change', () => {
  for (const p of [second, shelved]) {
    const got = offersFor(p, bench('2026-12-01T00:00:00Z'), true);
    assert.deepEqual([got.edit, got.archive, got.remove, got.restore, got.earlier, got.targets.length], [false, false, false, false, null, 0]);
  }
});

test('Download is the piece\u2019s file, only while it has a link', () => {
  const file = (url: string | null) => piece(1, 0, { file: { name: 'a.pdf', url } });
  assert.deepEqual(offersFor(file('/f'), bench(), false).download, { url: '/f', name: 'a.pdf' });
  assert.equal(offersFor(file(null), bench(), false).download, null);
  assert.equal(offersFor(first, bench(), false).download, null);
});

test('Undo names the seq of the reply, and there is none after a refusal or an Undo', () => {
  const archive = { type: 'archive', piece_id: 2 } as const;
  assert.deepEqual(undoOf(archive, { seq: 17, piece_id: 2 }), { type: 'undo', seq: 17 });
  assert.equal(undoOf(archive, { code: 'refused', reason: 'required', seq: 17, detail: '' }), null);
  assert.equal(undoOf({ type: 'undo', seq: 17 }, { seq: 18, piece_id: 2 }), null);
});

test('her lines about a result are those over the turns that made any version of it', () => {
  const made = [piece(1, 0), piece(2, 1, { version_of: 1 }), piece(3, 2)];
  const pieces = new Map(made.map((p) => [p.id, p]));
  const talks = [{ conversation: 1, at: '', pieces: new Map([[10, [1]], [11, [3]], [12, [2]]]), lines: [
    { key: 'a', author: 'ashley' as const, text: 'the first', at: '', turn: 10 },
    { key: 'b', author: 'ashley' as const, text: 'another thing', at: '', turn: 11 },
    { key: 'c', author: 'person' as const, text: 'mine', at: '', turn: 12 },
  ] }];
  assert.deepEqual(linesAbout(made[1]!, pieces, talks).map((l) => [l.piece.id, l.text]), [[1, 'the first']]);
});
