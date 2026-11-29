import assert from 'node:assert/strict';
import { test } from 'node:test';
import { YOU, CATALOGUE_PATH, crumbFor, isCataloguePath, isRoomPath, menuFor, NAV, roomForPath } from './rooms.ts';

test('the catalogue page is a path under the connections room, and only that path', () => {
  assert.equal(isCataloguePath('/connections/catalogue'), true);
  assert.equal(isCataloguePath('/connections/catalogue/'), true);
  assert.equal(roomForPath('/connections/catalogue').id, 'connections');
  for (const path of ['/connections', '/connections/catalogue/x', '/catalogue']) assert.equal(isCataloguePath(path), false, path);
});

const titles = new Map([[12, 'Shelf for the printer']]);
const labels = (path: string) => crumbFor(path, titles).map((c) => c.label);

test('the crumb names the Desk, a bench by its title, and a Set up room under Set up', () => {
  assert.deepEqual(crumbFor('/', titles), [{ label: 'Desk', href: null }]);
  assert.deepEqual(crumbFor('/workshop/12', titles), [
    { label: 'Desk', href: '/' },
    { label: 'Benches', href: '/workshop' },
    { label: 'Shelf for the printer', href: null },
  ]);
  assert.deepEqual(labels('/workshop/13'), ['Desk', 'Benches', 'Bench']);
  assert.deepEqual(labels('/workshop'), ['Desk', 'Benches']);
  assert.deepEqual(crumbFor('/devices', titles), [{ label: 'Desk', href: '/' }, { label: 'Set up', href: null }, { label: 'Devices & kiosks', href: null }]);
  assert.deepEqual(crumbFor(CATALOGUE_PATH, titles).map((c) => [c.label, c.href]),
    [['Desk', '/'], ['Set up', null], ['Connections', '/connections'], ['Model catalogue', null]]);
  assert.deepEqual(labels('/nowhere'), ['Desk']);
});

test('a member\'s menu leaves out only the model catalogue, and the Desk rooms come before Set up', () => {
  const all = menuFor(true);
  const member = menuFor(false);
  assert.deepEqual(all.map((e) => e.label), ['Benches', 'Household', 'Devices & kiosks', 'Usage', 'Connections', 'Model catalogue']);
  assert.deepEqual(all.filter((e) => !member.some((m) => m.path === e.path)).map((e) => e.path), [CATALOGUE_PATH]);
  assert.deepEqual(all.map((e) => e.group), ['desk', 'setup', 'setup', 'setup', 'setup', 'setup']);
});

// Every page the shell opens must be named somewhere: by a menu entry, or by a crumb that says more than "Desk".
function unnamed(rows: typeof NAV): string[] {
  const paths = [...NAV.map((r) => r.path), '/workshop/7', CATALOGUE_PATH];
  assert.ok(paths.every((p) => isRoomPath(p) || p === CATALOGUE_PATH), 'every probe is a page the shell opens');
  const menu = menuFor(true, rows);
  return paths.filter((p) => p !== '/' && !menu.some((e) => e.path === p) && crumbFor(p, titles, rows).length < 2);
}

test('every room path has a crumb or a menu entry, and the check goes red when a row is dropped', () => {
  assert.deepEqual(unnamed(NAV), []);
  assert.deepEqual(unnamed(NAV.filter((r) => r.id !== 'devices')), ['/devices']);
});

test('every You row opens a room path, and the check goes red for one that does not', () => {
  const stray = (rows: readonly { path: string }[]) => rows.filter((r) => !isRoomPath(r.path)).map((r) => r.path);
  assert.ok(YOU.length > 0);
  assert.deepEqual(stray(YOU), []);
  assert.deepEqual(stray([...YOU, { path: '/nowhere' }]), ['/nowhere']);
});
