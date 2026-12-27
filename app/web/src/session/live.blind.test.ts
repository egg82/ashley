import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// live.ts imports extensionless siblings and a parameter property, which node's strip-only loader cannot run, so the
// module is bundled as the client's own build does and loaded from that bundle. Its neighbours (the feed, her state, the
// api client) read browser globals on load and none is exercised here, so each is replaced by an empty stand-in.
const stubs: Record<string, string> = {
  '../api/client': 'export const liveFeed = () => null;',
  '../shell/her/moves': 'export const herMoved = () => {}; export const benchChangedBy = () => {};',
  '../shell/her/state': 'export const herLive = () => {}; export const herLiveLost = () => {};',
  '../api/screens': 'export const reportVisibility = async () => {};',
  '../speech/announce': 'export const announced = async (clip) => { (globalThis.announced ??= []).push(clip); };',
  './screen': 'export const screenToken = "t"; export const benchChatShown = { value: null }; export const createReporting = () => ({ start() {}, stop() {} });',
  './feed': 'export const createFeed = (_open, handlers) => { globalThis.feedHandlers = handlers; return { up: () => false, open: () => {}, close: () => {} }; };',
};
const built = await build({
  entryPoints: [fileURLToPath(new URL('./live.ts', import.meta.url))], bundle: true, write: false, format: 'esm',
  platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const code = built.outputFiles[0]!.text;
await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`);

test('an announcement the feed hears goes to the page\'s announcer with its clip', () => {
  const world = globalThis as unknown as { feedHandlers: { heard: (e: unknown) => void }; announced?: string[] };
  world.feedHandlers.heard({ type: 'announce', clip: 'tok-a' });
  world.feedHandlers.heard({ type: 'turn', thread: 'person:1:web' });
  assert.deepEqual(world.announced, ['tok-a']);
});
