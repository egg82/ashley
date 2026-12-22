import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// The chat menu's filing buttons, bundled with the chat and the open projects held here.
const stubs: Record<string, string> = {
  './openChat': `export const summary = { value: { id: 5, title: 'Shelf', bench_id: 9 } };
    export const bench = { get value() { return { bench: globalThis.bench }; } };`,
  './joining': `export const moveTo = async () => null; export const becomeProject = async () => 1;`,
  '../project/projects': `export const projectPath = (id) => '/project/' + id;`,
  // A closed project is not among the open ones this holds.
  '../workshop/model/benches': `export const benches = { value: [{ id: 2, title: 'Garden' }] };`,
  'preact/hooks': `export const useState = (v) => [v, () => {}];`,
  'preact-iso': `export const useLocation = () => ({ route() {} });`,
};
const built = await build({
  stdin: {
    contents: `export { Filing } from './Filing.tsx'; export { renderToString } from 'preact-render-to-string';`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const { Filing, renderToString } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('./Filing') & typeof import('preact-render-to-string');
const g = globalThis as unknown as { bench: { id: number; bench_listed: boolean; closed_at: string | null } };

test('a chat in a project, open or closed, is offered no way into one; a loose chat is', () => {
  const menu = () => renderToString(Filing({ done() {} })!);
  g.bench = { id: 9, bench_listed: true, closed_at: '2026-12-01T10:00:00Z' };
  assert.equal(Filing({ done() {} }), null);
  g.bench = { id: 9, bench_listed: true, closed_at: null };
  assert.equal(Filing({ done() {} }), null);
  g.bench = { id: 9, bench_listed: false, closed_at: null };
  assert.match(menu(), /Move to project[^]*Make it a project/);
});
