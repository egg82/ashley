import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/board', hash: '', origin: 'http://x' },
  document: { documentElement: { dataset: {} }, querySelector: () => null },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

const built = await build({
  stdin: {
    contents: `import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { LocationProvider } from 'preact-iso';
      import { Sidebar } from './Sidebar.tsx';
      import { SavedPanel } from './SavedPanel.tsx';
      import { TabBar } from './TabBar.tsx';
      import { WhereYouLeftOff } from '../../rooms/her/home/WhereYouLeftOff.tsx';
      export const tabs = (path) => renderToString(h(LocationProvider, { url: path }, h(TabBar, {})));
      export const leftOff = () => renderToString(h(WhereYouLeftOff, {}));
      import { benches } from '../../rooms/workshop/model/benches.ts';
      import { chats } from '../../rooms/chat/chats.ts';
      export const side = (person, path) => renderToString(h(LocationProvider, { url: path }, h(Sidebar, { person })));
      import { kept } from '../../rooms/saved/saved.ts';
      export const saved = (path = '/') => renderToString(h(LocationProvider, { url: path }, h(SavedPanel, {})));
      export { benches, chats, kept };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { side, saved, tabs, leftOff, benches, chats, kept } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  side: (person: object, path: string) => string;
  saved: (path?: string) => string;
  tabs: (path: string) => string;
  leftOff: () => string;
  benches: { value: object[] };
  chats: { value: object[] };
  kept: { value: object[] };
};
const sam = { id: 1, name: 'Sam Reed', household_id: 1, admin: true };
const hrefs = (html: string) => [...html.matchAll(/<a [^>]*href="([^"]+)"/g)].map((m) => m[1]);

test('the sidebar links the pages, each open bench as a project, the room screens, the person and Settings', () => {
  benches.value = [{ id: 7, title: 'Living room shelf', chat_count: 3 }, { id: 9, title: 'Garden irrigation', chat_count: 1 }];
  assert.deepEqual(hrefs(side(sam, '/board')), [
    '/', '/', '/find', '/board', '/house', '/workshop', '/project/7', '/project/9', '/chat', '/kiosk', '/you', '/settings/household',
  ]);
});

test('the page the path names is the one marked current', () => {
  benches.value = [{ id: 7, title: 'Living room shelf', chat_count: 3 }];
  assert.equal(side(sam, '/house').match(/aria-current="page"/g)?.length, 1);
  assert.match(side(sam, '/house'), /aria-current="page"[^>]*>(<svg.*?<\/svg>)?The house/);
  assert.match(side(sam, '/project/7'), /aria-current="page"[^>]*>(<svg.*?<\/svg>)?<span>Living room shelf<\/span><small class="sb-count">3</);
  assert.equal(side(sam, '/settings/devices').match(/aria-current="page"/g)?.length, 1);
  assert.equal(side(sam, '/nowhere').match(/aria-current="page"/g), null);
});

test('with no open bench there is no project link, and the Saved slot draws nothing', () => {
  benches.value = [];
  assert.equal(hrefs(side(sam, '/')).filter((h) => h!.startsWith('/project/')).length, 0);
  assert.equal(saved(), '');
});

test('Recent chats lists each chat as a link to its page, marks the open one, and has a + for a new chat', () => {
  chats.value = [{ id: 4, title: 'Espresso grinder dial-in' }, { id: 3, title: 'Radiator clearance' }];
  benches.value = [];
  const html = side(sam, '/chat/3');
  assert.deepEqual(hrefs(html).filter((h) => h!.startsWith('/chat')), ['/chat/4', '/chat/3', '/chat']);
  assert.match(html, /aria-current="page"[^>]*><span>Radiator clearance/);
  assert.equal(html.match(/aria-current="page"/g)?.length, 1);
  assert.match(html, /aria-label="New chat"/);
  assert.ok(html.indexOf('Projects') < html.indexOf('Recent chats'));
  chats.value = [];
  assert.equal(hrefs(side(sam, '/')).filter((h) => h!.startsWith('/chat/')).length, 0);
});

test('All chats is at /chat: under the sidebar\'s Recent chats, beside "Where you left off", and the phone\'s Chats tab', () => {
  benches.value = [];
  chats.value = [{ id: 4, title: 'Espresso grinder dial-in', last_active_at: '2026-12-20T10:20:00Z' }];
  assert.match(side(sam, '/chat'), /<a [^>]*href="\/chat"[^>]*aria-current="page"[^>]*>All chats|<a [^>]*aria-current="page"[^>]*href="\/chat"[^>]*>All chats/);
  assert.match(leftOff(), /<a [^>]*href="\/chat"[^>]*>All chats/);
  assert.match(tabs('/chat'), /<a(?=[^>]*href="\/chat")(?=[^>]*aria-current="page")[^>]*>(<svg.*?<\/svg>)?Chats</);
  chats.value = [];
});

test('the Saved panel shows in a chat only: a project has its own Saved section, and other pages have none', () => {
  kept.value = [{ save: { id: 1, bench_id: 7, piece_id: 3, newest_id: 3, saved_at: '2026-12-20T10:20:00Z' }, title: 'Wall bracket',
    kind: '3D model', of: undefined, thumb: { is: 'glyph' }, chat: 5, number: 1, versions: [],
    offers: { edit: false, archive: true, restore: false, remove: true, earlier: null, targets: [], links: [], download: null } }];
  assert.match(saved('/chat/5'), /Wall bracket/);
  for (const path of ['/', '/settings/household', '/project/7', '/board']) assert.equal(saved(path), '', path);
  kept.value = [];
});
