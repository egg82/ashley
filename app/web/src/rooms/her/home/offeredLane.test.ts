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
      export { h } from 'preact'; export { renderToString } from 'preact-render-to-string';`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const page = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./Lanes') & typeof import('../desk/Pocket') & typeof import('../../../session/work') &
  typeof import('preact') & typeof import('preact-render-to-string');

const item = (id: number, lane: WorkItem['lane'], title: string): WorkItem => ({
  kind: 'proposal', id, title, lane, state: 'waiting_on_you', at: '2026-11-27T10:00:00Z', can_tap: true, can_undo: false, repeats: false,
});
const WAITING = item(1, 'waiting', 'Asked and waiting');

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
  test(`${name} puts her names on a row's two buttons, beside the line that says what would run`, () => {
    holding({ ...WAITING, yes_label: 'Aye', no_label: 'Nay' });
    assert.match(section(draw(), 'waiting'), /Asked and waiting.*>\s*Aye\s*<.*>\s*Nay\s*</s);
    assert.doesNotMatch(section(draw(), 'waiting'), />\s*(Agree|No thanks)\s*</);
  });
}
