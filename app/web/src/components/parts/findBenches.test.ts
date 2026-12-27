// The benches Find lists, the closed ones with Reopen.
// Bundled with esbuild as find.test.ts is; `FindBenches` holds no hooks, so it is called as a function.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { build, type Plugin } from 'esbuild';
import type { BenchSummary } from '../../api/types';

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

const NEW = bench(2, 'Balcony watering', '2026-11-20T09:00:00Z', { piece_count: 1 });
const SHUT = bench(3, 'Spare key box', '2026-10-05T09:00:00Z', { closed_at: '2026-10-09T09:00:00Z', piece_count: 0 });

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

test('benches that could not be read are named as unknown, never as none; before they are read it says so', () => {
  const down = textOf(parts.FindBenches({ benches: null, onOpen: () => undefined, onReopen: () => undefined, failed: null }));
  assert.match(down, /unknown.*Couldn't read the projects/);
  assert.doesNotMatch(down, /No project/);
  assert.match(textOf(parts.FindBenches({ benches: undefined, onOpen: () => undefined, onReopen: () => undefined, failed: null })), /Reading/);
});
