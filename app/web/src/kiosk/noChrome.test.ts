import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// The kiosk is a shared screen outside the person's shell (`main.tsx`): it draws no sidebar and no crumb in any state, and
// nothing under shell/frame/ is in what it imports, so a later change cannot add either without turning this red.
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false }),
  location: { search: '', pathname: '/kiosk', hash: '' },
  document: { documentElement: { dataset: {} }, querySelector: () => null },
});
const built = await build({
  stdin: {
    contents: `import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { Kiosk } from './Kiosk.tsx';
      import { layout, pairing } from './state.ts';
      export const draw = (state, arranged) => { pairing.value = state; layout.value = arranged; return renderToString(h(Kiosk, {})); };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  metafile: true, loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { draw } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  draw: (state: string, arranged: unknown) => string;
};
const TELLS = ['class="sidebar"', 'class="crumb"', 'class="topbar"'];

test('the kiosk renders no sidebar and no crumb in any state', () => {
  const states: [string, unknown][] = [['checking', null], ['unpaired', null], ['unreachable', null], ['paired', null]];
  for (const [state, arranged] of states) {
    const html = draw(state, arranged);
    assert.ok(html.includes('<'), `${state}: the kiosk drew something`);
    for (const tell of TELLS) assert.ok(!html.includes(tell), `${state} has ${tell}`);
  }
});

test('the check can fail: the shell\'s top bar draws what it looks for, and the kiosk bundle holds none of it', async () => {
  const inputs = Object.keys(built.metafile.inputs);
  assert.ok(inputs.some((f) => f.includes('kiosk/Kiosk.tsx')));
  assert.deepEqual(inputs.filter((f) => f.includes('shell/frame/')), []);
  const shell = await build({
    stdin: { contents: `export { Sidebar } from './Sidebar.tsx'; export { TopBar } from './TopBar.tsx';`,
      resolveDir: fileURLToPath(new URL('../shell/frame/', import.meta.url)), loader: 'tsx' },
    bundle: true, write: false, metafile: true, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
    loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
  });
  assert.ok(Object.keys(shell.metafile.inputs).some((f) => f.includes('shell/frame/Sidebar.tsx')), 'the probe sees frame files');
  assert.ok(TELLS.every((t) => shell.outputFiles[0]!.text.includes(t.replace('class="', '').replace('"', ''))), 'the tells are what the bar draws');
});
