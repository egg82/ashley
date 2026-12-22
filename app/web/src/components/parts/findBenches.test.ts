// The benches Find lists: every bench, most recently opened first, the closed ones under their own heading with Reopen.
// Bundled with esbuild as find.test.ts is; `FindBenches` holds no hooks, so it is called as a function.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { build, type Plugin } from 'esbuild';
import type { BenchSummary } from '../../api/types';
import { benchRows, showsBenches, toggled } from './findView.ts';

const motionStub: Plugin = {
  name: 'motion-stub',
  setup(b) {
    b.onResolve({ filter: /shell\/motion$/ }, () => ({ path: 'motion', namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const reduced = () => true; export const pause = async () => {};', loader: 'js' }));
  },
};

const dir = mkdtempSync(join(tmpdir(), 'find-benches-'));
const outfile = join(dir, 'find-benches.mjs');
await build({
  stdin: { contents: "export * from './FindBenches.tsx';", resolveDir: import.meta.dirname, loader: 'ts' },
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

const bench = (id: number, title: string, opened_at: string, over: Partial<BenchSummary> = {}): BenchSummary =>
  ({ id, title, opened_at, closed_at: null, work: [], piece_count: 2, last_changed_at: null, thread: 't', chat_count: 0, bench_listed: true, ...over });

const OLD = bench(1, 'Pump bracket', '2026-11-01T09:00:00Z');
const NEW = bench(2, 'Balcony watering', '2026-11-20T09:00:00Z', { piece_count: 1 });
const SHUT = bench(3, 'Spare key box', '2026-10-05T09:00:00Z', { closed_at: '2026-10-09T09:00:00Z', piece_count: 0 });
const SHUT_LATER = bench(4, 'Shed shelves', '2026-10-30T09:00:00Z', { closed_at: '2026-10-31T09:00:00Z' });

test('open benches list the most recently opened first, and the closed ones after, by when they were opened', () => {
  const rows = benchRows([OLD, NEW], [SHUT, SHUT_LATER]);
  assert.deepEqual(rows.open.map((b) => b.id), [2, 1]);
  assert.deepEqual(rows.closed.map((b) => b.id), [4, 3]);
});

test('the list shows in the benches scope while the box is empty, never in the plain scope, and typing searches instead', () => {
  assert.equal(showsBenches('benches', ''), true);
  assert.equal(showsBenches('benches', '  '), true);
  assert.equal(showsBenches(null, ''), false);
  assert.equal(showsBenches('benches', 'glue'), false);
  assert.equal(showsBenches(null, 'benches'), false);
});

test('the Benches chip switches the scope on and back off', () => {
  assert.equal(toggled(null), 'benches');
  assert.equal(toggled('benches'), null);
});

test('each open bench is a row with its pieces and when it was opened; the closed ones are under their own heading', () => {
  const tree = parts.FindBenches({ benches: benchRows([OLD, NEW], [SHUT]), onOpen: () => undefined, onReopen: () => undefined, failed: null });
  const text = textOf(tree);
  assert.match(text, /Projects.*Balcony watering.*1 piece.*opened Nov 20.*Pump bracket.*2 pieces.*opened Nov 1/);
  assert.match(text, /Closed projects.*Spare key box.*no pieces.*closed Oct 9.*Reopen/);
  assert.equal(find(tree, (n) => n.props?.['aria-label'] === 'Closed projects').length, 1);
});

test('following a row opens that bench, and Reopen reopens it without opening it', () => {
  const opened: number[] = [];
  const reopened: number[] = [];
  const tree = parts.FindBenches({ benches: { open: [NEW], closed: [SHUT] }, onOpen: (id: number) => opened.push(id), onReopen: (id: number) => reopened.push(id), failed: null });
  const clicks = find(tree, (n) => typeof n.props?.onClick === 'function').map((n) => n.props!.onClick as () => void);
  assert.equal(clicks.length, 3);
  clicks.forEach((c) => c());
  assert.deepEqual(opened, [2, 3]);
  assert.deepEqual(reopened, [3]);
});

test('a reopen that failed says so on its row; with no benches the part says nothing is open', () => {
  const failed = textOf(parts.FindBenches({ benches: { open: [], closed: [SHUT] }, onOpen: () => undefined, onReopen: () => undefined, failed: 3 }));
  assert.match(failed, /Spare key box.*Didn't reopen/);
  assert.match(failed, /No project is open/);
  const none = textOf(parts.FindBenches({ benches: { open: [], closed: [] }, onOpen: () => undefined, onReopen: () => undefined, failed: null }));
  assert.match(none, /No project yet/);
});

test('benches that could not be read are named as unknown, never as none; before they are read it says so', () => {
  const down = textOf(parts.FindBenches({ benches: null, onOpen: () => undefined, onReopen: () => undefined, failed: null }));
  assert.match(down, /unknown.*Couldn't read the projects/);
  assert.doesNotMatch(down, /No project/);
  assert.match(textOf(parts.FindBenches({ benches: undefined, onOpen: () => undefined, onReopen: () => undefined, failed: null })), /Reading/);
});
