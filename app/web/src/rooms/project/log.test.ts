import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { logEntries, logFull, RECENT } from './log.ts';

type Read = Parameters<typeof logEntries>[0];
type Row = Read['recent'][number];

const row = (seq: number, extra: Partial<Row> = {}): Row => (
  { seq, at: `t${seq}`, author: 'person', person_id: 1, type: 'edit', outcome: 'accepted', piece_id: 7, by_turn: null, undone_by: null, ...extra });
const hers = (seq: number, by_turn: number, extra: Partial<Row> = {}) => row(seq, { author: 'ashley', person_id: null, by_turn, ...extra });
const read = (recent: Row[], extra: { undo_next?: number | null; closed_at?: string | null } = {}) => ({
  recent, undo_next: extra.undo_next ?? null, bench: { closed_at: extra.closed_at ?? null },
  pieces: [{ id: 7, title: 'Wall bracket' }], shelf: [{ id: 8, title: 'Old sag' }],
}) as unknown as Read;
const rows = (recent: Row[], extra?: Parameters<typeof read>[1]) => logEntries(read(recent, extra)).flatMap((e) => e.rows);

test('each command type has its own words, with the title when it names a piece', () => {
  const said: [Row['type'], string, string][] = [
    ['add', 'added', 'added a result'], ['edit', 'edited', 'edited a result'], ['move', 'moved', 'moved a result'],
    ['remove', 'removed', 'removed a result'], ['run', 'ran', 'ran some code'], ['propose', 'proposed installing', 'proposed an install'],
    ['install', 'approved installing', 'approved an install'], ['archive', 'archived', 'archived a result'],
    ['restore', 'restored', 'restored a result'], ['undo', 'took back a change to', 'took back a change'],
    ['rename', 'renamed', 'renamed the project'], ['link', 'linked', 'linked two results'], ['unlink', 'unlinked', 'unlinked two results'],
    ['save', 'saved', 'saved a result'], ['unsave', 'unsaved', 'unsaved a result'],
  ];
  for (const [type, withTitle, alone] of said) {
    const [named, bare] = [rows([row(1, { type })])[0]!, rows([row(1, { type, piece_id: null })])[0]!];
    assert.deepEqual([named.did, named.title, named.piece], [withTitle, 'Wall bracket', 7], type);
    assert.deepEqual([bare.did, bare.title, bare.piece], [alone, null, null], type);
  }
});

test('what changes nothing, and what was refused, is not listed', () => {
  assert.deepEqual(rows([row(1, { type: 'cue' }), row(2, { type: 'point' }), row(3, { type: 'surfaced' }), row(4, { outcome: 'held' })]), []);
});

test('a type this client does not know gets a neutral line', () => {
  const unknown = 'polish' as Row['type'];
  assert.equal(rows([row(1, { type: unknown })])[0]!.did, 'made a change to');
  assert.equal(rows([row(1, { type: unknown, piece_id: null })])[0]!.did, 'made a change');
});

test('newest first, who did it, an archived piece by its title, and one that is gone is not pressable', () => {
  const got = rows([row(1, { piece_id: 8 }), hers(2, 5, { piece_id: 99 })]);
  assert.deepEqual(got.map((r) => [r.seq, r.hers, r.title, r.piece]), [[2, true, "a result that's no longer here", null], [1, false, 'Old sag', 8]]);
});

test('an undone change says so and takes no undo of its turn', () => {
  const [entry] = logEntries(read([hers(1, 5, { undone_by: 3 })]));
  assert.equal(entry!.rows[0]!.undone, true);
  assert.equal(entry!.turnSeq, null);
});

test('neighbouring changes of one turn of hers are one entry, across a cue but not across another change', () => {
  const got = logEntries(read([hers(1, 5), row(2, { type: 'cue' }), hers(3, 5), hers(4, 6), row(5), hers(6, 6), row(7, { by_turn: 8 }), row(8, { by_turn: 8 })]));
  assert.deepEqual(got.map((e) => e.rows.map((r) => r.seq)), [[8], [7], [6], [5], [4], [3, 1]]);
  assert.deepEqual(got.map((e) => e.turnSeq), [null, null, 6, null, 4, 1]);
});

test('a turn is taken back by one of its changes that can still be undone', () => {
  const [entry] = logEntries(read([hers(1, 5), hers(2, 5, { type: 'run' }), hers(3, 5, { undone_by: 9 })]));
  assert.equal(entry!.turnSeq, 1);
  assert.equal(logEntries(read([hers(2, 5, { type: 'run' })]))[0]!.turnSeq, null);
});

test('only the change the server names takes an Undo of its own', () => {
  assert.deepEqual(rows([row(1), row(2)], { undo_next: 2 }).map((r) => r.canUndo), [true, false]);
});

test('a closed project offers no Undo', () => {
  const got = logEntries(read([row(1), hers(2, 5)], { undo_next: 2, closed_at: 'then' }));
  assert.deepEqual(got.flatMap((e) => [e.turnSeq, ...e.rows.map((r) => r.canUndo)]), [null, false, null, false]);
});

test('a read carrying as many commands as the server sends is full', () => {
  const many = Array.from({ length: RECENT }, (_, i) => row(i + 1));
  assert.equal(logFull(many), true);
  assert.equal(logFull(many.slice(1)), false);
});

test('the full count is the one the server is set to', () => {
  const rules = JSON.parse(readFileSync(new URL('../../../../ashley/workshop/workshop.json', import.meta.url), 'utf8')) as { recent_commands: number };
  assert.equal(RECENT, rules.recent_commands);
});
