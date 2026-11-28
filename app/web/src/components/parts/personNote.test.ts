import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// The card renders the real fact components over a stubbed `fetch`: forgetting a fact on it must say so, and the hold
// button's description must exist on the card.
const here = fileURLToPath(new URL('.', import.meta.url));
const built = await build({
  stdin: {
    contents: `import { signal } from '@preact/signals';
      import { renderToString } from 'preact-render-to-string';
      import { h } from 'preact';
      import { PersonCard } from './Person.tsx';
      import { forget } from '../../rooms/memory/memory.ts';
      export const source = { facts: signal([]), prints: signal([]), name: signal('Maya'), read: async () => {}, owns: () => true,
        speakers: signal(undefined), enrolment: signal({ step: 'idle' }), pickSpeaker: async () => {},
        enrolOn: async () => {}, watchEnrolment: async () => {}, leaveEnrolment: () => {} };
      export const draw = () => renderToString(h(PersonCard, { source }));
      export { forget };`,
    resolveDir: here, loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /session\/session/ }, () => ({ path: 'session', namespace: 'stub' }));
    b.onResolve({ filter: /shell\/her\/state/ }, () => ({ path: 'state', namespace: 'stub' }));
    b.onLoad({ filter: /^session$/, namespace: 'stub' }, () => ({ contents: 'export const load = async () => {}; export const person = { value: null };', loader: 'js' }));
    b.onLoad({ filter: /^state$/, namespace: 'stub' }, () => ({ contents: 'export const roomReached = () => {};', loader: 'js' }));
  } }],
});
(globalThis as { matchMedia?: unknown }).matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
(globalThis as { location?: unknown }).location = { pathname: '/', search: '', hash: '', href: 'http://x/', origin: 'http://x' };
(globalThis as { document?: unknown }).document = { documentElement: { dataset: {} } };
const card = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  draw(): string;
  forget(id: number): Promise<string>;
};
(globalThis as { fetch?: unknown }).fetch = async () => new Response(JSON.stringify({ deleted: 1 }), { status: 200, headers: { 'content-type': 'application/json' } });

test('the card carries the hold hint, and a toast that is hidden until something is said', () => {
  const html = card.draw();
  assert.match(html, /id="forget-how"/);
  assert.match(html, /<div class="toast"[^>]*role="status"[^>]*hidden/);
});

test('forgetting a fact on the card says it is gone for good, in the forgetting colour', async () => {
  assert.equal(await card.forget(5), 'ok');
  const html = card.draw();
  assert.match(html, /class="toast forgot"/);
  assert.match(html, /Forgotten for good/);
  assert.doesNotMatch(html, /class="toast forgot"[^>]*hidden/);
});
