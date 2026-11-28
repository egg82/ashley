import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { NAV, roomForPath } from './rooms.ts';

// The Memory room is gone: what she knows is the person card, reminders and what she did on her own are on the board. A
// route written as `/memory` anywhere in the client would land on her room, so none may be written. `/api/memory/...`
// and `rooms/memory/` (the facts the card draws) are not that route.
const LINK = /(?<![\w.])\/memory(?![\w-])/;

function sources(dir: URL): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    if (e.isDirectory()) return e.name === 'node_modules' ? [] : sources(new URL(`${e.name}/`, dir));
    return /\.(ts|tsx)$/.test(e.name) && !/\.test\.ts$/.test(e.name) && e.name !== 'schema.d.ts' ? [fileURLToPath(new URL(e.name, dir))] : [];
  });
}

test('the scan can find a planted route to the room, and passes the paths that are not one', () => {
  assert.ok(LINK.test("route('/memory?tab=reminders')"));
  assert.ok(LINK.test('href="/memory"'));
  assert.ok(!LINK.test("fetch('/api/memory/remembered')"));
  assert.ok(!LINK.test("import { facts } from '../rooms/memory/memory'"));
});

test('no client source names a route to the Memory room, and no room answers to it', () => {
  const files = sources(new URL('../', import.meta.url));
  assert.ok(files.length > 100, 'the scan saw the client');
  const found = files.filter((f) => readFileSync(f, 'utf8').split('\n').some((l) => LINK.test(l)));
  assert.deepEqual(found, []);
  assert.equal(NAV.some((r) => r.id === ('memory' as string) || r.path === '/memory'), false);
  assert.equal(roomForPath('/memory').id, 'her');
});
