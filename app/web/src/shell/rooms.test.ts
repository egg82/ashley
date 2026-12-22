import assert from 'node:assert/strict';
import { test } from 'node:test';
import { YOU, CATALOGUE_PATH, MOVED, chatOf, crumbFor, isCataloguePath, isChatList, isRoomPath, NAV, pathTo, projectOf, roomForPath } from './rooms.ts';

test('the catalogue page is a path under the connections room, and only that path', () => {
  assert.equal(isCataloguePath('/settings/connections/catalogue'), true);
  assert.equal(isCataloguePath('/settings/connections/catalogue/'), true);
  assert.equal(roomForPath('/settings/connections/catalogue').id, 'connections');
  for (const path of ['/settings/connections', '/settings/connections/catalogue/x', '/catalogue', '/connections/catalogue']) assert.equal(isCataloguePath(path), false, path);
});

const titles = new Map([[12, 'Shelf for the printer']]);
const labels = (path: string) => crumbFor(path, titles).map((c) => c.label);

test('the crumb names the page, a bench by its title, and a settings area under Settings', () => {
  assert.deepEqual(crumbFor('/', titles), [{ label: 'Home', href: null }]);
  assert.deepEqual(crumbFor('/board', titles), [{ label: 'Her board', href: null }]);
  assert.deepEqual(labels('/project/13'), ['Projects', 'Project']);
  assert.deepEqual(labels('/workshop'), ['Projects']);
  assert.deepEqual(crumbFor('/settings/devices', titles), [{ label: 'Settings', href: '/settings/household' }, { label: 'Devices & kiosks', href: null }]);
  assert.deepEqual(crumbFor(CATALOGUE_PATH, titles).map((c) => [c.label, c.href]),
    [['Settings', '/settings/household'], ['Connections', '/settings/connections'], ['Model catalogue', null]]);
  assert.deepEqual(labels('/nowhere'), ['Home']);
});

test('every page has its own route, a settings area lives under /settings, and no two share a path', () => {
  const paths = NAV.map((r) => r.path);
  assert.equal(new Set(paths).size, paths.length);
  for (const path of ['/', '/find', '/board', '/house', '/you', '/workshop']) assert.ok(paths.includes(path), path);
  assert.ok(NAV.filter((r) => r.group === 'settings').every((r) => r.path.startsWith('/settings/')));
  assert.equal(roomForPath('/find').id, 'find');
  assert.equal(roomForPath('/settings/usage').id, 'spend');
  assert.equal(roomForPath('/settings/her').id, 'manner');
  assert.equal(roomForPath('/settings/needs').id, 'needs');
  assert.deepEqual(crumbFor('/settings/her', new Map()).map((c) => c.label), ['Settings', 'Her']);
});

test('an earlier path still names a route (her words link it) and moves under Settings', () => {
  for (const [from, to] of Object.entries(MOVED)) {
    assert.ok(isRoomPath(from), from);
    assert.ok(isRoomPath(to) || isCataloguePath(to), to);
  }
  assert.equal(isRoomPath('/nowhere'), false);
});

test('every You row opens a room path, and the check goes red for one that does not', () => {
  const stray = (rows: readonly { path: string }[]) => rows.filter((r) => !isRoomPath(r.path)).map((r) => r.path);
  assert.ok(YOU.length > 0);
  assert.deepEqual(stray(YOU), []);
  assert.deepEqual(stray([...YOU, { path: '/nowhere' }]), ['/nowhere']);
});

test('/chat/<id> names a chat: its own room, a shell route, and a crumb under Chats with its title', () => {
  assert.equal(chatOf('/chat/12'), 12);
  assert.equal(chatOf('/chat/12/'), 12);
  for (const path of ['/chat', '/chat/x', '/chat/12/more', '/chats/12']) assert.equal(chatOf(path), null, path);
  for (const path of ['/chat', '/chat/']) assert.equal(isChatList(path), true, path);
  for (const path of ['/chat/12', '/chat/x', '/chats']) assert.equal(isChatList(path), false, path);
  assert.equal(roomForPath('/chat/12').id, 'chat');
  assert.equal(isRoomPath('/chat/12'), true);
  assert.deepEqual(crumbFor('/chat/12', titles, NAV, 'Radiator clearance'), [{ label: 'Chats', href: '/chat' }, { label: 'Radiator clearance', href: null }]);
  assert.deepEqual(crumbFor('/chat/12', titles, NAV).map((c) => c.label), ['Chats', 'Chat']);
});

test('a project has its own page, its chats and itself crumb to the project, and it is where a bench is opened', () => {
  assert.equal(projectOf('/project/12'), 12);
  assert.equal(projectOf('/project/12/'), 12);
  assert.equal(projectOf('/project'), null);
  assert.equal(projectOf('/workshop/12'), null);
  assert.equal(pathTo('workshop', 12), '/project/12');
  assert.equal(pathTo('workshop', null), '/workshop');
  assert.equal(isRoomPath('/workshop/12'), true);
  assert.equal(roomForPath('/project/12').id, 'project');
  assert.equal(isRoomPath('/project/12'), true);
  assert.deepEqual(crumbFor('/project/12', titles), [{ label: 'Projects', href: '/workshop' }, { label: 'Shelf for the printer', href: null }]);
  assert.deepEqual(crumbFor('/chat/3', titles, NAV, 'Oak finish', { id: 12, title: 'Shelf for the printer' }), [
    { label: 'Shelf for the printer', href: '/project/12' },
    { label: 'Oak finish', href: null },
  ]);
});
