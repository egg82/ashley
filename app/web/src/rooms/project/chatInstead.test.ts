import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/project/9', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
});

let listed = false;
let chats = [{ id: 5 }];
globalThis.fetch = (async (input: string) => new Response(JSON.stringify(
  input === '/api/benches/9' ? { bench: { id: 9, bench_listed: listed, chat_count: 1 } } : { chats, next: null }))) as unknown as typeof fetch;

const built = await build({
  stdin: { contents: "export * from './projects.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { chatInstead } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./projects');

test('an unlisted bench\'s page is its chat, at the same piece', async () => {
  assert.equal(await chatInstead(9, ''), '/chat/5');
  assert.equal(await chatInstead(9, '#piece-12'), '/chat/5#piece-12');
});

test('a listed project stays, even with one chat', async () => {
  listed = true;
  assert.equal(await chatInstead(9, ''), null);
  listed = false;
});

test('an unlisted bench whose chat is gone keeps its page', async () => {
  chats = [];
  assert.equal(await chatInstead(9, ''), null);
});
