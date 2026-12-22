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
      import { benches } from '../../rooms/workshop/model/benches.ts';
      export const side = (person, path) => renderToString(h(LocationProvider, { url: path }, h(Sidebar, { person })));
      export const saved = () => renderToString(h(SavedPanel, {}));
      export { benches };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { side, saved, benches } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  side: (person: object, path: string) => string;
  saved: () => string;
  benches: { value: object[] };
};
const sam = { id: 1, name: 'Sam Reed', household_id: 1, admin: true };
const hrefs = (html: string) => [...html.matchAll(/<a [^>]*href="([^"]+)"/g)].map((m) => m[1]);

test('the sidebar links the pages, each open bench as a project, the room screens, the person and Settings', () => {
  benches.value = [{ id: 7, title: 'Living room shelf' }, { id: 9, title: 'Garden irrigation' }];
  assert.deepEqual(hrefs(side(sam, '/board')), [
    '/', '/', '/find', '/board', '/house', '/workshop', '/workshop/7', '/workshop/9', '/kiosk', '/you', '/settings/household',
  ]);
});

test('the page the path names is the one marked current', () => {
  benches.value = [{ id: 7, title: 'Living room shelf' }];
  assert.equal(side(sam, '/house').match(/aria-current="page"/g)?.length, 1);
  assert.match(side(sam, '/house'), /aria-current="page"[^>]*>(<svg.*?<\/svg>)?The house/);
  assert.match(side(sam, '/workshop/7'), /aria-current="page"[^>]*>(<svg.*?<\/svg>)?<span>Living room shelf/);
  assert.equal(side(sam, '/settings/devices').match(/aria-current="page"/g)?.length, 1);
  assert.equal(side(sam, '/nowhere').match(/aria-current="page"/g), null);
});

test('with no open bench there is no project link, and the Saved slot draws nothing', () => {
  benches.value = [];
  assert.equal(hrefs(side(sam, '/')).filter((h) => h!.startsWith('/workshop/')).length, 0);
  assert.equal(saved(), '');
});
