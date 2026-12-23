import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Writes from './reminderWrites.ts';
import type * as Forms from './ReminderForms.tsx';

// reminderWrites.ts reaches the api, the session and the board's reader; each is a stand-in. The api writes what it was
// asked to `globalThis.sent` and answers or refuses as `globalThis.answer` says; the reader counts its reads.
const stubs: Record<string, string> = {
  '../../../api/board': `export const createReminder = async (b) => { globalThis.sent.push(['POST', b]); const a = globalThis.answer; if (a instanceof Error) throw a; return a; };
    export const setReminderMethod = async (id, m) => { globalThis.sent.push(['PATCH', id, m]); const a = globalThis.answer; if (a instanceof Error) throw a; return a; };`,
  '../../../api/client': `globalThis.ApiError ??= class extends Error { constructor(status) { super('x'); this.status = status; } };
    export const ApiError = globalThis.ApiError;`,
  '../../../api/benches': `export const getWorkshopKinds = async () => ({ work_kinds: [{ name: 'research', label: 'Research' }] });`,
  '../../../session/session': `export const load = async () => {};`,
  '../../../session/work': `export const loadWork = async () => { globalThis.reads++; };`,
};
const resolveDir = fileURLToPath(new URL('../../../..', import.meta.url));
async function load<T>(entry: string): Promise<T> {
  const built = await build({
    entryPoints: [fileURLToPath(new URL(entry, import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
    jsx: 'automatic', jsxImportSource: 'preact',
    plugins: [{ name: 'stubs', setup(b) {
      b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
      b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js', resolveDir }));
    } }],
  });
  return (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as T;
}
const g = globalThis as { sent?: unknown[]; reads?: number; answer?: unknown; ApiError?: new (s: number) => Error };
const sent = (g.sent = []);
g.reads = 0;
const writes = await load<typeof Writes>('./reminderWrites.ts');
const forms = await load<typeof Forms>('./ReminderForms.tsx');
const body = { what: 'Call the vet', local_at: '2026-12-01T09:00', every: 1, repeat: null, method: null };

test('adding a reminder on the board posts it and reads the board again', async () => {
  g.answer = { id: 1 };
  const before = g.reads!;
  assert.equal(await writes.create(body), 'ok');
  assert.deepEqual(sent.at(-1), ['POST', body]);
  assert.equal(g.reads, before + 1);
});

test('changing a reminder\'s method patches that reminder, and clearing it sends null', async () => {
  g.answer = { id: 7 };
  assert.equal(await writes.setMethod(7, 'research'), 'ok');
  assert.deepEqual(sent.at(-1), ['PATCH', 7, 'research']);
  await writes.setMethod(7, null);
  assert.deepEqual(sent.at(-1), ['PATCH', 7, null]);
});

test('a refused write is named refused, reads nothing again, and the forms word the reason', async () => {
  g.answer = new g.ApiError!(422);
  const before = g.reads!;
  assert.equal(await writes.setMethod(7, 'research'), 'refused');
  assert.equal(await writes.create(body), 'refused');
  assert.equal(g.reads, before);
  assert.match(forms.said('refused'), /needs a repeat/);
  assert.match(forms.said('unreachable'), /Can't reach her/);
  g.answer = new g.ApiError!(404);
  assert.equal(await writes.setMethod(7, null), 'gone');
  assert.equal(g.reads, before + 1);
});
