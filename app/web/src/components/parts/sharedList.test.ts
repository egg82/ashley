// The list part is .tsx, which node cannot import, so the test bundles it with esbuild, as `registry.test.ts` does. A
// shared screen's list has nothing to press, and an item's text is text.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { build } from 'esbuild';
import { KINDS } from '../../kiosk/layout.ts';

const outfile = join(mkdtempSync(join(tmpdir(), 'list-')), 'list.mjs');
await build({
  stdin: { contents: "export * from './SharedList.tsx';", resolveDir: import.meta.dirname, loader: 'ts' },
  bundle: true, format: 'esm', outfile, jsx: 'automatic', jsxImportSource: 'preact', logLevel: 'silent',
});
const parts = await import(pathToFileURL(outfile).href);

interface Node { type?: unknown; props?: { children?: unknown; [k: string]: unknown } }

/** Every vnode and string under `node`, with function components called. */
function drawn(node: unknown, out: unknown[] = []): unknown[] {
  if (Array.isArray(node)) node.forEach((n) => drawn(n, out));
  else if (node && typeof node === 'object') {
    const { type, props } = node as Node;
    out.push(node);
    drawn(typeof type === 'function' ? (type as (p: unknown) => unknown)(props) : props?.children, out);
  } else out.push(node);
  return out;
}

test('the shared list is a kiosk part with nothing to press and its items as plain text', () => {
  assert.ok(KINDS.includes('todo'));
  const read = { state: 'shown', list: { title: 'Shopping', open_items: ['<b>Oat milk</b>'], more_open: 6 } };
  const all = drawn(parts.SharedList({ read }));
  const nodes = all.filter((n): n is Node => typeof n === 'object' && n !== null);
  assert.equal(nodes.filter((n) => ['button', 'input', 'a'].includes(n.type as string)).length, 0);
  assert.equal(nodes.filter((n) => n.props?.dangerouslySetInnerHTML !== undefined).length, 0);
  assert.ok(all.includes('<b>Oat milk</b>') && all.includes('and 6 more'));
});
