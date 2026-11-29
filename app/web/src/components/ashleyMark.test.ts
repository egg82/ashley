import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// The mark drawn to a string: away and waiting are attributes over any activity state, and unreachable drops both.
const built = await build({
  stdin: {
    contents: `import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { AshleyMark, badgeText } from './AshleyMark.tsx';
      export const draw = (props) => renderToString(h(AshleyMark, props));
      export { badgeText };`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
});
const { draw, badgeText } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  draw: (props: Record<string, unknown>) => string;
  badgeText: (n: number) => string;
};
const STATES = ['idle', 'listening', 'thinking', 'speaking'];

test('with neither prop the mark draws no overlay, as the kiosk draws it', () => {
  for (const state of [...STATES, 'unreachable']) {
    const svg = draw({ state });
    assert.doesNotMatch(svg, /<[^>]*class="am-(satellite|wait-ring|badge|away-core)"|<svg[^>]*data-(away|waiting)/);
  }
});

test('away draws the satellite and the hollow core over every activity state', () => {
  for (const state of STATES) {
    const svg = draw({ state, away: true });
    assert.match(svg, /<svg[^>]*data-away/);
    assert.match(svg, /class="am-satellite"/);
    assert.match(svg, /class="am-away-core"/);
    assert.match(svg, new RegExp(`data-state="${state}"`));
    assert.doesNotMatch(svg, /class="am-wait-ring"/);
  }
});

test('waiting draws the dashed ring and the count over every activity state, and zero draws nothing', () => {
  for (const state of STATES) {
    const svg = draw({ state, waiting: 3 });
    assert.match(svg, /class="am-wait-ring"/);
    assert.match(svg, /<svg[^>]*data-waiting="3"/);
    assert.match(svg, /<text[^>]*>3<\/text>/);
    assert.doesNotMatch(svg, /class="am-satellite"/);
    assert.doesNotMatch(draw({ state, waiting: 0 }), /class="am-(wait-ring|badge)"/);
  }
});

test('away and waiting together draw both', () => {
  const svg = draw({ state: 'thinking', away: true, waiting: 2 });
  assert.match(svg, /class="am-satellite"/);
  assert.match(svg, /class="am-wait-ring"/);
  assert.match(svg, /aria-label="Ashley, away, 2 waiting on you"/);
});

test('unreachable drops both overlays', () => {
  const svg = draw({ state: 'unreachable', away: true, waiting: 5 });
  assert.match(svg, /data-state="unreachable"/);
  assert.doesNotMatch(svg, /<[^>]*class="am-(satellite|wait-ring|badge|away-core)"|<svg[^>]*data-(away|waiting)/);
  assert.match(svg, /aria-label="Ashley"/);
});

test('the badge reads a digit, then 9+', () => {
  assert.equal(badgeText(1), '1');
  assert.equal(badgeText(9), '9');
  assert.equal(badgeText(10), '9+');
});

test('the sparks orbit on transforms: an offset-path animation repaints the whole mark every frame', () => {
  const svg = draw({ state: 'thinking' });
  assert.doesNotMatch(svg, /offset-(path|distance)/);
  assert.equal(svg.match(/class="am-spark"/g)?.length, 2);
});
