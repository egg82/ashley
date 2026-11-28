import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Drop from './dropOnBench.ts';

// dropOnBench.ts imports extensionless siblings, so it is bundled as the client's own build does, with the api client
// and the uploader replaced by stand-ins that record their calls in `calls` and answer from `upload`.
type Calls = { opened: unknown[]; closed: number[]; sent: unknown[]; closeFails: boolean };
const stubs: Record<string, string> = {
  '../../../api/client': `export const openBench = async (body) => { globalThis.calls.opened.push(body); return { id: 7 }; };
    export const closeBench = async (id) => {
      if (globalThis.calls.closeFails) throw new Error('500');
      globalThis.calls.closed.push(id);
      return { id };
    };
    export const sendOnBench = async (id, body) => { globalThis.calls.sent.push([id, body]); return {}; };`,
  '../../workshop/model/upload': `export const uploadAll = async () => globalThis.upload;`,
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./dropOnBench.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const code = built.outputFiles[0]!.text;
const { dropOnBench, dropped } = (await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)) as typeof Drop;

const g = globalThis as unknown as { calls: Calls; upload: unknown };
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });

beforeEach(() => {
  g.calls = { opened: [], closed: [], sent: [], closeFails: false };
});

test('an accepted drop opens its bench with the file on it and sends the words there', async () => {
  g.upload = [{ ok: true, piece: 3 }];
  assert.equal(await dropOnBench('web', [cat]), 7);
  assert.deepEqual(g.calls.closed, []);
  assert.deepEqual(g.calls.sent, [[7, { text: 'I put this here.', piece_id: 3 }]]);
  assert.equal(dropped.value.said, null);
});

test('a refused drop puts its new bench away and says why', async () => {
  g.upload = [{ ok: false, why: 'too_large' }];
  assert.equal(await dropOnBench('web', [cat]), null);
  assert.deepEqual(g.calls.closed, [7]);
  assert.deepEqual(g.calls.sent, []);
  assert.match(dropped.value.said ?? '', /larger than a bench takes/);
  assert.equal(dropped.value.bench, null);
});

test('when the new bench cannot be put away, she says it is still there', async () => {
  g.upload = [{ ok: false, why: 'unsupported' }];
  g.calls.closeFails = true;
  assert.equal(await dropOnBench('web', [cat]), null);
  assert.match(dropped.value.said ?? '', /still there/);
});

test('a bench that took anything is not put away', async () => {
  g.upload = [{ ok: true, piece: null }, { ok: false, why: 'too_large' }];
  assert.equal(await dropOnBench('web', [cat, cat]), null);
  assert.deepEqual(g.calls.closed, []);
  assert.equal(dropped.value.bench, 7);
});
