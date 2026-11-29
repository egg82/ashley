// Find's part is .tsx, which node cannot import, so the test bundles it with esbuild as registry.test.ts does. The
// records list and `follow` hold no hooks, so they are called as functions and their vnode text read.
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
import { dayOf, destinationOf, findView } from './findView.ts';
import type { Destination, FindSource } from './sources.ts';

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

function find(node: unknown, pick: (n: Node) => boolean, out: Node[] = []): Node[] {
  if (Array.isArray(node)) node.forEach((n) => find(n, pick, out));
  else if (node && typeof node === 'object') {
    if (pick(node as Node)) out.push(node as Node);
    find((node as Node).props?.children, pick, out);
  }
  return out;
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

test('typing lists the records grouped by kind, in the order the part keeps, each with its title and date', () => {
  const view = findView(ALL);
  assert.deepEqual(view.groups.map((g) => g.heading), ['What she knows', 'Conversations', 'Workshop', 'Prints', 'Money']);
  assert.deepEqual(view.groups[2]?.records.map((r) => r.ref), ['12/90', '12']);
  const text = textOf(parts.FindRecords({ results: ALL, onFollow: () => undefined }));
  assert.match(text, /What she knows.*spare key is under the blue pot.*Nov 2/);
  assert.match(text, /Money.*Hardware store.*Nov 3/);
  assert.equal(dayOf(rec('workshop', '1', 'x')), null);
});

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

test('each kind\'s follow goes to where it lives', () => {
  assert.deepEqual(destinationOf(PIECE), { to: 'bench', bench: 12, piece: 90 });
  assert.deepEqual(destinationOf(BENCH), { to: 'bench', bench: 12, piece: null });
  assert.deepEqual(destinationOf(TURN), { to: 'conversation', conversation: 31, turn: 412 });
  assert.deepEqual(destinationOf(FACT), { to: 'person' });
  assert.equal(destinationOf(PRINT).to, 'nowhere');
  assert.equal(destinationOf(SPEND).to, 'nowhere');
  assert.equal(destinationOf(rec('conversation', '412', 'x')).to, 'nowhere');
});

test('following a bench or piece opens the bench framed on it; the rest is shown by the part, with its destination', () => {
  const calls: string[] = [];
  const shown: [string, Destination][] = [];
  const tree = parts.FindRecords({ results: ALL, onFollow: (r: FoundRecord) => parts.follow(r, stubSource(calls), (rec: FoundRecord, to: Destination) => shown.push([rec.kind, to])) });
  const buttons = find(tree, (n) => typeof n.props?.onClick === 'function');
  assert.equal(buttons.length, ALL.found.length);
  buttons.forEach((b) => (b.props?.onClick as () => void)());
  assert.deepEqual(calls, ['bench 12 90', 'bench 12 null']);
  assert.deepEqual(shown.map(([k, to]) => `${k} ${to.to}`), ['memory person', 'conversation conversation', 'print nowhere', 'transaction nowhere']);
});

test('a print and a ledger record have no screen, and the part says so rather than linking nowhere', () => {
  const why = (r: FoundRecord) => { const to = destinationOf(r); return to.to === 'nowhere' ? to.why : ''; };
  assert.match(why(PRINT), /no print library screen yet/);
  assert.match(why(SPEND), /no money screen yet/);
});

test('Find is a signed-in person\'s part: the kiosk cannot place it and draws nothing for it', () => {
  assert.ok(PERSON_KINDS.includes('find'));
  assert.ok(!LAYOUT_KINDS.includes('find' as never));
  assert.ok(!KINDS.includes('find'));
  const kiosk = { controls: {}, home: {}, attention: {}, printer: {}, conversation: () => 'talk' };
  assert.equal(parts.drawPart('find', kiosk), null);
  const person = { ...kiosk, find: stubSource() };
  assert.notEqual(parts.drawPart('find', person), null);
});
