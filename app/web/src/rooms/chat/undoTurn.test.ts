import assert from 'node:assert/strict';
import { test } from 'node:test';
import { refusedSays, turnUndoOf } from './undoTurn.ts';

type Line = Parameters<typeof turnUndoOf>[1];
type Row = Parameters<typeof turnUndoOf>[3][number];

const line = (turn: number, author: Line['author'], follows = false): Line => ({ key: `t${turn}`, turn, author, follows, text: '', at: '' });
const row = (seq: number, extra: Partial<Row> = {}): Row => (
  { seq, at: '', author: 'ashley', person_id: null, type: 'edit', outcome: 'accepted', piece_id: 7, by_turn: 1, undone_by: null, ...extra });
const [asked, answer] = [line(1, 'person'), line(2, 'ashley')];
const of = (recent: Row[], lines: Line[] = [asked, answer], ids: number[] = [7]) => turnUndoOf(lines, lines.at(-1)!, ids, recent);

test('an answer to a turn that changed the bench takes an undo naming one of its commands', () => {
  assert.deepEqual(of([row(4), row(5, { type: 'remove' })]), { seq: 4, done: false });
});

test('only her accepted, undoable changes of the message count', () => {
  for (const other of [{ author: 'person' }, { outcome: 'held' }, { type: 'run' }, { type: 'undo' }, { by_turn: null }, { by_turn: 9 }] as Partial<Row>[]) {
    assert.equal(of([row(4, other)]), null, JSON.stringify(other));
  }
});

test('it is done only when every change has been undone', () => {
  assert.equal(of([row(4, { undone_by: 8 }), row(5)])!.done, false);
  assert.equal(of([row(4, { undone_by: 8 }), row(5, { undone_by: 9 })])!.done, true);
});

test('a line still to be answered takes none, and the answer after it does', () => {
  const held = line(2, 'ashley', true);
  assert.equal(of([row(4)], [asked, held]), null);
  assert.deepEqual(of([row(4)], [asked, held, line(3, 'ashley')]), { seq: 4, done: false });
});

test('a message before her last answer is not this one', () => {
  assert.equal(of([row(4)], [asked, answer, line(3, 'person'), line(4, 'ashley')]), null);
});

test('two messages with changes, or changes to pieces the answer does not name, take none', () => {
  const two = [asked, line(3, 'person'), answer];
  assert.equal(of([row(4), row(5, { by_turn: 3 })], two), null);
  assert.deepEqual(of([row(4)], two), { seq: 4, done: false });
  assert.equal(of([row(4)], two, []), null);
});

test('a rename names no piece: only a lone message takes its undo', () => {
  const renamed = [row(4, { type: 'rename', piece_id: null })];
  assert.deepEqual(of(renamed, [asked, answer], []), { seq: 4, done: false });
  assert.equal(of(renamed, [asked, line(3, 'person'), answer], []), null);
});

test('a refusal says nothing was undone and gives each reason once', () => {
  const refused = [{ seq: 4, reason: 'changed_since' as const }, { seq: 5, reason: 'changed_since' as const }, { seq: 6, reason: 'full' as const }];
  const says = refusedSays({ code: 'refused', reason: 'changed_since', detail: '', refused });
  assert.ok(says.startsWith('Nothing was undone. '));
  assert.equal(says.split('the piece has changed since').length, 2);
  assert.ok(says.includes('No room for another piece'));
});
