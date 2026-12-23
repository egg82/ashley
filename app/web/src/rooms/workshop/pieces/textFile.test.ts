import assert from 'node:assert/strict';
import { test } from 'node:test';
import { csvTable, readText, shownAs } from './textFile.ts';

test('a file is shown by its media type, then its extension', () => {
  assert.deepEqual(shownAs('text/markdown', 'a.md'), { as: 'markdown' });
  assert.deepEqual(shownAs('text/plain', 'notes.MD'), { as: 'markdown' });
  assert.deepEqual(shownAs('text/csv', 'a.csv'), { as: 'table' });
  assert.deepEqual(shownAs('text/plain', 'moisture.py'), { as: 'code', language: 'python' });
  assert.deepEqual(shownAs('application/json', 'config'), { as: 'code', language: 'json' });
  assert.deepEqual(shownAs('text/plain', 'packing'), { as: 'text' });
  assert.deepEqual(shownAs('application/pdf', 'a.pdf'), { as: 'pdf' });
  assert.equal(shownAs('application/zip', 'a.py'), null);
});

/** A server that sends `body` whole, or honours the range asked. */
function serve(body: Uint8Array<ArrayBuffer>, ranged: boolean) {
  const real = globalThis.fetch;
  globalThis.fetch = async (_url, init) => {
    const last = Number(/-(\d+)/.exec(new Headers(init?.headers).get('range')!)![1]);
    if (!ranged || last >= body.length - 1) return new Response(body);
    return new Response(body.slice(0, last + 1), { status: 206, headers: { 'content-range': `bytes 0-${last}/${body.length}` } });
  };
  return () => { globalThis.fetch = real; };
}

test('only the front of a long file is read, whether or not the range is honoured', async () => {
  for (const ranged of [true, false]) {
    const restore = serve(new TextEncoder().encode('abcdefghij'), ranged);
    assert.deepEqual(await readText('/f', 4), { text: 'abcd', cut: true });
    assert.deepEqual(await readText('/f', 10), { text: 'abcdefghij', cut: false });
    restore();
  }
});

test('a character split by the cut is left off', async () => {
  const restore = serve(new TextEncoder().encode('ab é'), true);
  assert.deepEqual(await readText('/f', 4), { text: 'ab ', cut: true });
  restore();
});

test('a CSV is read with its quoted fields, and says when it stops', () => {
  assert.deepEqual(csvTable('a,b\r\n1,"x, ""y""\nz"\n\n2,\n', false),
    { head: ['a', 'b'], rows: [['1', 'x, "y"\nz'], ['2', '']], moreRows: false, moreColumns: false });
  assert.deepEqual(csvTable('a\n1\n2\n3\n', false, 2).rows, [['1'], ['2']]);
  assert.equal(csvTable('a\n1\n2\n3\n', false, 2).moreRows, true);
  assert.equal(csvTable('a\n1\n2\n', false, 2).moreRows, false);
  assert.deepEqual(csvTable('a\n1\n2', true), { head: ['a'], rows: [['1']], moreRows: true, moreColumns: false });
  const wide = csvTable('a,b,c\n1,2,3\n', false, 5, 2);
  assert.deepEqual([wide.head, wide.moreColumns], [['a', 'b'], true]);
});
