import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const pushed: string[] = [];
const location = { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' };
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location,
  document: { hidden: false, activeElement: null, documentElement: { dataset: {} }, querySelector: () => null,
    addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  dispatchEvent: () => true,
  history: { pushState(_: unknown, __: string, to: string) { pushed.push(to); }, replaceState() {} },
  HTMLTextAreaElement: class {}, HTMLInputElement: class {}, HTMLElement: class {}, PopStateEvent: class {},
});
globalThis.fetch = (async () => new Response(JSON.stringify({ benches: [] }))) as unknown as typeof fetch;

const built = await build({
  stdin: {
    contents: "export * from './moves.ts'; export { bench, summary } from '../../rooms/chat/openChat.ts';",
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const moves = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./moves') & Pick<typeof import('../../rooms/chat/openChat'), 'bench' | 'summary'>;

function shows(path: string, bench_listed: boolean): void {
  location.pathname = path;
  pushed.length = 0;
  moves.elsewhere.value = null;
  moves.summary.value = { id: 5, title: 'Shelf', bench_id: 9 } as typeof moves.summary.value;
  moves.bench.value = { bench: { id: 9, bench_listed } } as typeof moves.bench.value;
}

test('following her to a loose chat\'s bench from its chat or its bench view goes nowhere', () => {
  for (const path of ['/chat/5', '/chat/5/bench']) {
    shows(path, false);
    moves.herMoved('project', 9);
    moves.benchChangedBy(9, 'her');
    assert.deepEqual(pushed, []);
    assert.equal(moves.elsewhere.value, null);
  }
});

test('a chat in a listed project, or another chat, is not that bench\'s page', () => {
  shows('/chat/5', true);
  moves.herMoved('project', 9);
  assert.deepEqual(pushed, ['/project/9']);
  shows('/chat/6', false);
  moves.herMoved('project', 9);
  assert.deepEqual(pushed, ['/project/9']);
});
