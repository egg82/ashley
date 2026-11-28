import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const asked: string[] = [];
const scrolled: string[] = [];
Object.assign(globalThis, {
  matchMedia: () => ({ matches: true, addEventListener() {}, removeEventListener() {} }),
  location: { search: '' },
  document: {
    documentElement: { dataset: {} },
    querySelector: (at: string) => { asked.push(at); return { scrollIntoView: () => scrolled.push(at) }; },
  },
});

const built = await build({
  stdin: {
    contents: `import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { PocketBar, showSection } from './PocketBar.tsx';
      export const bar = () => renderToString(h(PocketBar, {}));
      export { showSection };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { bar, showSection } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  bar: () => string;
  showSection: (at: string) => void;
};

test('the foot bar has Find and House as named buttons, the glyphs hidden from a screen reader', () => {
  const html = bar();
  const buttons = [...html.matchAll(/<button[^>]*>(.*?)<\/button>/g)].map((m) => m[1]!.replace(/<span aria-hidden="true">[^<]*<\/span>/, ''));
  assert.deepEqual(buttons, ['Find', 'House']);
});

test('a button scrolls its section of the Pocket into view', () => {
  showSection('.pocket-house');
  assert.deepEqual([asked.at(-1), scrolled.at(-1)], ['.pocket-house', '.pocket-house']);
});

test('the sections the bar scrolls to are in the Pocket', async () => {
  const { readFileSync } = await import('node:fs');
  const pocket = readFileSync(fileURLToPath(new URL('../../rooms/her/desk/Pocket.tsx', import.meta.url)), 'utf8');
  for (const at of ['pocket-find', 'pocket-house']) assert.ok(pocket.includes(`class="${at}"`) || pocket.includes(`${at}"`), at);
});
