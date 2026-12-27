// Find's part is .tsx, which node cannot import, so the test bundles it with esbuild as registry.test.ts does. The
// records list holds no hooks, so it is called as a function and its vnode text read.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { build, type Plugin } from 'esbuild';
import type { FindResults, FoundRecord } from '../../api/types';
import { KINDS } from '../../kiosk/layout.ts';
import { LAYOUT_KINDS, PERSON_KINDS } from './kinds.ts';
import type { FindSource } from './sources.ts';

const motionStub: Plugin = {
  name: 'motion-stub',
  setup(b) {
    b.onResolve({ filter: /shell\/motion$/ }, () => ({ path: 'motion', namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const reduced = () => true; export const pause = async () => {};', loader: 'js' }));
  },
};

const dir = mkdtempSync(join(tmpdir(), 'find-'));
const outfile = join(dir, 'find.mjs');
await build({
  stdin: { contents: "export * from './registry.tsx'; export * from './Find.tsx';", resolveDir: import.meta.dirname, loader: 'ts' },
  bundle: true, format: 'esm', outfile, jsx: 'automatic', jsxImportSource: 'preact', logLevel: 'silent', plugins: [motionStub],
});
const parts = await import(pathToFileURL(outfile).href);

interface Node { props?: { children?: unknown; [k: string]: unknown } }

function textOf(node: unknown): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(textOf).join(' ');
  return textOf((node as Node).props?.children);
}

const rec = (kind: FoundRecord['kind'], ref: string, title: string, over: Partial<FoundRecord> = {}): FoundRecord =>
  ({ kind, ref, title, when: null, dated: null, confirmed: true, within: null, ...over });

const FACT = rec('memory', '7', 'The spare key is under the blue pot', { when: '2026-11-02T10:00:00Z' });
const TURN = rec('conversation', '412', 'Did we decide on the glue?', { when: '2026-11-20T09:00:00Z', within: '31' });
const PIECE = rec('workshop', '12/90', 'Bracket glue notes');
const BENCH = rec('workshop', '12', 'Pump bracket');
const PRINT = rec('print', '5', 'benchy.3mf', { when: '2026-10-01T09:00:00Z' });
const SPEND = rec('transaction', '88', 'Hardware store', { dated: '2026-11-03' });
const ALL: FindResults = { found: [PRINT, FACT, SPEND, TURN, PIECE, BENCH], answered: ['memory', 'conversation', 'workshop', 'print', 'transaction'], unreachable: [] };

test('a source that could not answer is named, and is not read as having nothing', () => {
  const down: FindResults = { found: [FACT], answered: ['memory'], unreachable: ['transaction', 'print'] };
  const text = textOf(parts.FindRecords({ results: down, onFollow: () => undefined }));
  assert.match(text, /Couldn't reach the ledger\./);
  assert.match(text, /Couldn't reach the print library\./);
  const alone = textOf(parts.FindRecords({ results: { found: [], answered: [], unreachable: ['transaction'] }, onFollow: () => undefined }));
  assert.match(alone, /Couldn't reach the ledger/);
  assert.doesNotMatch(alone, /Nothing she keeps matches/);
  assert.match(textOf(parts.FindRecords({ results: { found: [], answered: ['memory'], unreachable: [] }, onFollow: () => undefined })), /Nothing she keeps matches/);
});

test('a record that is not confirmed says so, and a confirmed one does not', () => {
  const text = textOf(parts.FindRecords({ results: { found: [rec('memory', '9', 'Maybe likes oat milk', { when: '2026-11-02T10:00:00Z', confirmed: false }), FACT], answered: ['memory'], unreachable: [] }, onFollow: () => undefined }));
  assert.match(text, /oat milk Nov 2\s+·\s+not confirmed/);
  assert.equal((text.match(/not confirmed/g) ?? []).length, 1);
});

function stubSource(calls: string[] = []): FindSource {
  return {
    find: async () => ALL,
    openBench: (bench, piece) => { calls.push(`bench ${bench} ${piece}`); },
    conversation: async () => { throw new Error('unused'); },
    benches: async () => ({ open: [], closed: [] }),
    reopen: async () => true,
    me: () => '3',
    ask: (words) => { calls.push(`ask ${words}`); },
  };
}

test('Find is a signed-in person\'s part: the kiosk cannot place it and draws nothing for it', () => {
  assert.ok(PERSON_KINDS.includes('find'));
  assert.ok(!LAYOUT_KINDS.includes('find' as never));
  assert.ok(!KINDS.includes('find'));
  const kiosk = { controls: {}, home: {}, attention: {}, printer: {}, conversation: () => 'talk' };
  assert.equal(parts.drawPart('find', kiosk), null);
  const person = { ...kiosk, find: stubSource() };
  assert.notEqual(parts.drawPart('find', person), null);
});
