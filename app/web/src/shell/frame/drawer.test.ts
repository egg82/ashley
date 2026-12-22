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
      import { TabBar } from './TabBar.tsx';
      import { Sidebar } from './Sidebar.tsx';
      export const tabs = (path, drawer) => renderToString(h(LocationProvider, { url: path }, h(TabBar, { drawer, onChats() {} })));
      export const side = (open) => renderToString(h(LocationProvider, { url: '/' }, h(Sidebar, { person: { name: 'Sam Lee' }, open })));`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { tabs, side } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  tabs: (path: string, drawer: boolean) => string;
  side: (open: boolean) => string;
};

test('the tab bar has the design\'s five tabs, the current page marked, and Chats opens the drawer', () => {
  const html = tabs('/house', false);
  const labels = [...html.matchAll(/<\/svg>([A-Za-z]+)</g)].map((m) => m[1]);
  assert.deepEqual(labels, ['Home', 'Chats', 'Find', 'House', 'Board']);
  assert.match(html, /href="\/house" aria-current="page"/);
  assert.match(html, /<button[^>]*aria-expanded="false"[^>]*aria-controls="sidebar"/);
  assert.match(tabs('/', true), /aria-expanded="true"/);
});

test('the sidebar is the drawer the buttons point at, open only when asked', () => {
  assert.match(side(true), /<aside class="sidebar open" id="sidebar"/);
  assert.match(side(false), /<aside class="sidebar" id="sidebar"/);
});
