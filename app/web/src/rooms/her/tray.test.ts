import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { addedTo, movedTo, refusedIn, retrying, takenOut, trayOn, undrawn, withMoved, withTray } from './tray.ts';

const made: string[] = [];
const revoked: string[] = [];
URL.createObjectURL = () => { made.push(`blob:${made.length + 1}`); return made.at(-1)!; };
URL.revokeObjectURL = (url) => void revoked.push(url);

const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });
const notes = new File(['y'], 'notes.pdf', { type: 'application/pdf' });
const names = (thread: string) => trayOn(thread).map((h) => h.file.name);

beforeEach(() => {
  for (const thread of ['a', 'b']) for (const h of trayOn(thread)) takenOut(thread, h.file);
  made.length = revoked.length = 0;
});

test('each pick joins the tray of its thread, and only an image has a thumbnail', () => {
  addedTo('a', [cat]);
  addedTo('a', [notes]);
  assert.deepEqual(names('a'), ['cat.jpg', 'notes.pdf']);
  assert.deepEqual(trayOn('a').map((h) => h.url), ['blob:1', null]);
  assert.deepEqual(names('b'), []);
});

test('a file taken out has its thumbnail revoked, and no other', () => {
  const dog = new File(['z'], 'dog.jpg', { type: 'image/jpeg' });
  addedTo('a', [cat, dog]);
  takenOut('a', cat);
  assert.deepEqual([names('a'), revoked], [['dog.jpg'], ['blob:1']]);
});

test('an image that cannot be drawn keeps its place without its thumbnail', () => {
  addedTo('a', [cat, notes]);
  undrawn('a', cat);
  assert.deepEqual([names('a'), trayOn('a').map((h) => h.url), revoked], [['cat.jpg', 'notes.pdf'], [null, null], ['blob:1']]);
});

test('a refused file stays with why, until it is sent again', () => {
  addedTo('a', [cat, notes]);
  refusedIn('a', notes, 'Not added.');
  assert.deepEqual(trayOn('a').map((h) => h.why), [null, 'Not added.']);
  retrying('a', [notes]);
  assert.deepEqual(trayOn('a').map((h) => h.why), [null, null]);
});

test('files move to another thread after what it holds, thumbnails kept; files added since stay', () => {
  addedTo('b', [notes]);
  addedTo('a', [cat]);
  addedTo('a', [new File(['l'], 'late.jpg', { type: 'image/jpeg' })]);
  movedTo('a', 'b', [cat]);
  assert.deepEqual([names('a'), names('b'), revoked], [['late.jpg'], ['notes.pdf', 'cat.jpg'], []]);
});

test('an emptied tray keeps nothing for its thread', () => {
  const held = [{ key: 1, file: cat, url: null, why: null }];
  assert.equal(withTray(new Map([['a', held]]), 'a', []).has('a'), false);
  assert.deepEqual([...withMoved(new Map([['a', held]]), 'a', 'b', [cat]).keys()], ['b']);
});
