import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// motion.ts reads the window when it loads; give it the little it asks for.
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false }),
  location: { search: '' },
  document: { documentElement: { dataset: {} } },
});

const built = await build({
  stdin: {
    contents: `import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { Crumb } from './Crumb.tsx';
      import { MarkMenu } from './MarkMenu.tsx';
      import { crumbFor, menuFor, NAV } from '../rooms.ts';
      export const menu = (person, path, bench) => renderToString(h(MarkMenu, { person, path, bench }));
      export const crumb = (path) => renderToString(h(Crumb, { trail: crumbFor(path, new Map([[12, 'Shelf']])) }));
      export { menuFor, NAV };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { menu, crumb, menuFor, NAV } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  menu: (person: object, path: string, bench: boolean) => string;
  crumb: (path: string) => string;
  menuFor: (admin: boolean) => { label: string; path: string }[];
  NAV: { path: string }[];
};
const member = { id: 1, name: 'Maya', household_id: 1, admin: false };
const admin = { ...member, admin: true };
const links = (html: string) => [...html.matchAll(/<a href="([^"]+)"[^>]*>([^<]+)<\/a>/g)].map((m) => [m[1], m[2]!.replace(/&amp;/g, '&')]).filter(([href]) => !href!.includes('#'));

test('the menu lists the rows menuFor gives, as links, and nothing else', () => {
  for (const [who, person] of [['member', member], ['admin', admin]] as const) {
    const expected = menuFor(who === 'admin').map((e) => [e.path, e.label]);
    assert.ok(expected.length > 0);
    assert.deepEqual(links(menu(person, '/', false)), expected, who);
  }
});

test('the model catalogue is for an admin, and Household, where People lives, shows to a member', () => {
  assert.ok(!menu(member, '/', false).includes('Model catalogue'));
  assert.ok(menu(admin, '/', false).includes('Model catalogue'));
  assert.ok(menu(member, '/', false).includes('Household'));
});

test('the menu groups You, Desk, Set up and This screen, with Account\'s rows and the motion row', () => {
  const html = menu(member, '/', false);
  const at = ['You · Maya', '>Desk<', '>Set up<', 'This screen'].map((h) => html.indexOf(h));
  assert.ok(at.every((i) => i >= 0), String(at));
  assert.deepEqual([...at].sort((a, b) => a - b), at);
  for (const row of ['What she knows about you', 'Sign out', 'Motion: full']) assert.ok(html.includes(row), row);
});

test('the button always draws a still copy of her mark; only on the Desk does it also hold the home dock', () => {
  const desk = menu(member, '/', false);
  assert.ok(desk.includes('data-dock-home') && desk.includes('mark-still') && desk.includes('<svg'));
  const bench = menu(member, '/workshop/12', true);
  assert.ok(!bench.includes('data-dock-home'));
  assert.ok(bench.includes('mark-still') && bench.includes('<svg'));
});

test('the button is named, and the room the page is on is marked current', () => {
  assert.ok(menu(member, '/devices', false).includes('aria-label="Ashley, menu"'));
  assert.ok(menu(member, '/devices', false).includes('aria-current="page"'));
  assert.ok(!menu(member, '/', false).includes('aria-current="page"'));
});

test('the crumb links every segment before the last and marks the last as the page', () => {
  const html = crumb('/workshop/12');
  assert.deepEqual(links(html), [['/', 'Desk'], ['/workshop', 'Benches']]);
  assert.ok(html.includes('aria-current="page"') && html.includes('Shelf'));
  assert.deepEqual(links(crumb('/')), []);
  assert.ok(NAV.length > 0);
});

test('the You group links the panels of the rooms that hold them', () => {
  const html = menu(member, '/', false);
  for (const [href, label] of [['/household#hh-quiet-h', 'Quiet hours'], ['/household#hh-trust-h', 'What she may just do'],
    ['/devices#dv-push-h', 'Notifications on this device'], ['/devices#dv-linked-h', 'Linked accounts']]) {
    assert.ok(html.includes(`<a href="${href}">${label}</a>`), label);
  }
});
