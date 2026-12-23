import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type { WorkItem } from '../../../api/types';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

// Home's lanes and the phone's list are drawn to a string over the board's own signals, bundled as one copy.
const built = await build({
  stdin: {
    contents: `export { Lanes } from './Lanes.tsx'; export { Pocket } from '../desk/Pocket.tsx';
      export { work, workState } from '../../../session/work.ts';
      export { answerTap, forgetAnswers, placed, withAnswered } from '../../../session/answers.ts'; export { h } from 'preact'; export { renderToString } from 'preact-render-to-string';`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const page = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./Lanes') & typeof import('../desk/Pocket') & typeof import('../../../session/work') &
  typeof import('../../../session/answers') &
  typeof import('preact') & typeof import('preact-render-to-string');

const item = (id: number, lane: WorkItem['lane'], title: string): WorkItem => ({
  kind: 'proposal', id, title, lane, state: 'waiting_on_you', at: '2026-11-27T10:00:00Z', can_tap: true, can_undo: false, repeats: false,
});
const WAITING = item(1, 'waiting', 'Asked and waiting');
const OFFERED = item(2, 'would_like', 'Offered unasked');
const HERS = item(3, 'on_her_own', 'Done by herself');

function holding(...items: WorkItem[]): void {
  page.work.value = items;
  page.workState.value = 'ready';
}

/** The markup of lane `lane`'s section, or '' when the screen draws none. */
function section(html: string, lane: string): string {
  return new RegExp(`<section[^>]*data-lane="${lane}".*?</section>`, 's').exec(html)?.[0] ?? '';
}

const home = () => page.renderToString(page.h(page.Lanes, { open: null }));
const talking = { phase: { value: 'idle' }, note: { value: null }, since: { value: 0 }, maxMs: { value: null }, cancel() {} } as never;
const phone = () => page.renderToString(page.h(page.Pocket, {
  open: null, head: null, thread: null, composer: { thread: 'person:1:web', disabled: false, send: async () => null, talking },
}));

for (const [name, draw] of [['Home', home], ['the phone', phone]] as const) {
  test(`${name} shows what she would like to do in its own lane, with its Agree, and not as waiting`, () => {
    holding(WAITING, OFFERED);
    const html = draw();
    assert.match(section(html, 'would_like'), /Would like to.*Offered unasked.*>\s*Agree\s*<.*>\s*No thanks\s*</s);
    assert.match(section(html, 'waiting'), /Asked and waiting/);
    assert.doesNotMatch(section(html, 'waiting'), /Offered unasked/);
    assert.match(section(html, 'waiting'), /class="b-count">(<!-- -->)?(· )?1</);
  });

  test(`${name} draws no Would like to lane when she offered nothing`, () => {
    holding(WAITING);
    const html = draw();
    assert.match(section(html, 'waiting'), /Asked and waiting/);
    assert.equal(section(html, 'would_like'), '');
    assert.doesNotMatch(html, /Would like to/);
  });
}

for (const [name, draw] of [['Home', home], ['the phone', phone]] as const) {
  test(`${name} puts her names on a row's two buttons, beside the line that says what would run`, () => {
    holding({ ...WAITING, yes_label: 'Aye', no_label: 'Nay' });
    assert.match(section(draw(), 'waiting'), /Asked and waiting.*>\s*Aye\s*<.*>\s*Nay\s*</s);
    assert.doesNotMatch(section(draw(), 'waiting'), />\s*(Agree|No thanks)\s*</);
  });
}

for (const [name, draw] of [['Home', home], ['the phone', phone]] as const) {
  test(`${name} keeps a row tapped No thanks in its place, saying Dropped, and no longer counts it`, async (t) => {
    t.after(() => page.forgetAnswers());
    holding(WAITING, item(4, 'waiting', 'Second in line'));
    globalThis.fetch = (async () => new Response(JSON.stringify({ conversation_id: 3, agreed: { interrupted: false, carried: [{ summary: 's', status: 'declined' }] } }))) as typeof fetch;
    await page.answerTap(1, 'decline', { row: { item: WAITING, at: 0 } });
    holding(item(4, 'waiting', 'Second in line'));
    const waiting = section(draw(), 'waiting');
    assert.match(waiting, /Asked and waiting.*Dropped.*Second in line/s);
    assert.equal(waiting.match(/No thanks/g)?.length, 1);
    assert.match(waiting, /class="b-count">(<!-- -->)?(· )?1</);
  });
}

test('rows answered one after another, in any order, keep their places', async (t) => {
  t.after(() => page.forgetAnswers());
  globalThis.fetch = (async () => new Response(JSON.stringify({ conversation_id: 3, agreed: { interrupted: false, carried: [] } }))) as typeof fetch;
  const rows = [item(1, 'waiting', 'A'), item(4, 'waiting', 'B'), item(5, 'waiting', 'C'), item(6, 'waiting', 'D')];
  for (const order of [[0, 1, 2, 3], [2, 1], [3, 0, 2]]) {
    page.forgetAnswers();
    let server = [...rows];
    for (const n of order) {
      await page.answerTap(rows[n]!.id, 'decline', { row: page.placed(rows[n]!, server) });
      server = server.filter((r) => r !== rows[n]);
    }
    assert.deepEqual(page.withAnswered(server).map((i) => i.title), ['A', 'B', 'C', 'D'], order.join());
  }
});

test("the phone's short list leaves what she did on her own to the full board", () => {
  holding(OFFERED, HERS);
  assert.doesNotMatch(phone(), /Done by herself/);
});
