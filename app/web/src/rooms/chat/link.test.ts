import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const built = await build({
  entryPoints: [fileURLToPath(new URL('./link.ts', import.meta.url))],
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
});
const { addLink, parseStart } =
  (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./link.ts');

test('a start is seconds, m:ss or h:mm:ss; empty is the beginning; anything else is null', () => {
  assert.deepEqual(['', ' 90 ', '1:30', '1:02:03'].map(parseStart), [0, 90, 90, 3723]);
  for (const bad of ['-1', '1.5', 'a', '1:60', '1:', ':30', '1:2:3:4', '1e3']) assert.equal(parseStart(bad), null, bad);
});

test("adding posts the link to the chat's links route and says how it ended", async () => {
  const asked: [string, unknown][] = [];
  const answers: (Response | Error)[] = [
    Response.json({ piece_id: 7 }),
    Response.json({ reason: 'bad_site' }, { status: 422 }),
    Response.json({ reason: 'full' }, { status: 409 }),
    Response.json({ detail: [] }, { status: 422 }),
    new Response('', { status: 410 }),
    new Response('', { status: 503 }),
    new TypeError('offline'),
  ];
  globalThis.fetch = async (path, init) => {
    asked.push([String(path), JSON.parse(String(init?.body))]);
    const next = answers.shift()!;
    if (next instanceof Error) throw next;
    return next;
  };
  const link = { kind: 'site', url: 'https://example.org', title: '', start: null } as const;
  assert.deepEqual(await addLink(9, link), { ok: true, piece: 7 });
  assert.deepEqual(asked[0], ['/api/chats/9/links', link]);
  for (const why of ['bad_site', 'full', 'failed', 'closed', 'failed', 'unreachable']) {
    assert.deepEqual(await addLink(9, link), { ok: false, why });
  }
});
