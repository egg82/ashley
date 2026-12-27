import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
});

const built = await build({
  stdin: { contents: "export * from './projects.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { makeChatIn } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./projects');

test('a chat made in a project names it', async () => {
  const asked: unknown[] = [];
  globalThis.fetch = (async (input: string, init?: RequestInit) => {
    asked.push([input, init?.method, init?.body]);
    return new Response(JSON.stringify({ id: 12 }), { status: 201 });
  }) as unknown as typeof fetch;
  assert.equal(await makeChatIn(9), 12);
  assert.deepEqual(asked, [['/api/chats', 'POST', '{"project":9}']]);
});
