// The cards beside her words on the kiosk, mounted for real so their effects and taps run: into the small document
// below, with every request recorded. What the shared screen draws asks nothing outside `/api/kiosk/`.
import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import { PART_KINDS } from '../components/parts/kinds.ts';

class Node_ {
  childNodes: Node_[] = [];
  parentNode: Node_ | null = null;
  attributes: Record<string, string> = {};
  listeners: Record<string, (this: Node_, e: { type: string; currentTarget: Node_ }) => void> = {};
  style = { setProperty: () => undefined, cssText: '' };
  dataset = {};
  data = '';
  localName: string;
  nodeType: number;
  constructor(localName: string, nodeType = 1) { this.localName = localName; this.nodeType = nodeType; }
  get firstChild(): Node_ | null { return this.childNodes[0] ?? null; }
  get nextSibling(): Node_ | null { return this.parentNode?.childNodes[this.parentNode.childNodes.indexOf(this) + 1] ?? null; }
  insertBefore(child: Node_, before: Node_ | null) {
    child.remove();
    child.parentNode = this;
    this.childNodes.splice(before ? this.childNodes.indexOf(before) : this.childNodes.length, 0, child);
    return child;
  }
  appendChild(child: Node_) { return this.insertBefore(child, null); }
  removeChild(child: Node_) { child.remove(); return child; }
  remove() {
    this.parentNode?.childNodes.splice(this.parentNode.childNodes.indexOf(this), 1);
    this.parentNode = null;
  }
  setAttribute(name: string, value: unknown) { this.attributes[name] = String(value); }
  removeAttribute(name: string) { delete this.attributes[name]; }
  addEventListener(name: string, listener: Node_['listeners'][string]) { this.listeners[name] = listener; }
  removeEventListener(name: string) { delete this.listeners[name]; }
  get html(): string {
    if (this.nodeType === 3) return this.data;
    const attributes = Object.entries(this.attributes).map(([k, v]) => ` ${k}="${v}"`).join('');
    return `<${this.localName}${attributes}>${this.childNodes.map((c) => c.html).join('')}</${this.localName}>`;
  }
  all(localName: string): Node_[] {
    return this.childNodes.flatMap((c) => [...(c.localName === localName ? [c] : []), ...c.all(localName)]);
  }
}

const resized = new Map<Node_, () => void>();
class Sizes {
  run: () => void;
  constructor(run: () => void) { this.run = run; }
  observe(el: Node_) { resized.set(el, this.run); }
  disconnect() { resized.forEach((run, el) => { if (run === this.run) resized.delete(el); }); }
}

const requests: string[] = [];
Object.assign(globalThis, {
  ResizeObserver: Sizes,
  matchMedia: () => ({ matches: false, addEventListener: () => undefined }),
  location: { search: '', pathname: '/kiosk', hash: '', origin: 'https://ashley.test' },
  document: {
    documentElement: { dataset: {} }, querySelector: () => null, addEventListener: () => undefined,
    createElement: (name: string) => new Node_(name), createElementNS: (_ns: string, name: string) => new Node_(name),
    createTextNode: (data: string) => Object.assign(new Node_('#text', 3), { data }),
  },
  fetch: async (url: string) => {
    requests.push(String(url));
    return new Response('{}', { status: 200, headers: { 'content-type': 'application/json' } });
  },
});

const built = await build({
  stdin: {
    contents: `import { h, render, Fragment, options } from 'preact';
      import { drawPart } from '../components/parts/registry.tsx';
      import { Thread } from '../rooms/her/Thread.tsx';
      import { PERSON_SOURCES } from '../session/parts.ts';
      import { KIOSK_SOURCES } from './sources.ts';
      import { Talk } from './Talk.tsx';
      import { controls } from './state.ts';
      options.requestAnimationFrame = (run) => setTimeout(run, 0);
      export { KIOSK_SOURCES, PERSON_SOURCES, controls };
      export const unmount = (from) => render(null, from);
      export const mountTalk = (into) => render(h(Talk, null), into);
      export const mountPart = (into, kind, sources, ref) => render(h(Fragment, null, drawPart(kind, sources, ref)), into);
      export const mountThread = (into, props) => render(h(Thread, { name: 'Hallway', thinking: false, conversation: null,
        readBack: async () => {}, answer: () => {}, ...props }), into);`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'tsx',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const page = await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`);

const drawn: Node_[] = [];
/** A place to mount into, unmounted when its test ends so no card's timer outlives it. */
function place(): Node_ {
  drawn.push(new Node_('div'));
  return drawn.at(-1)!;
}
afterEach(() => drawn.splice(0).forEach(page.unmount));
const wait = (ms = 20) => new Promise((done) => setTimeout(done, ms));
const REFS: Record<string, string> = {
  web: 'https://example.org/a', printer: '01P', person: '7', fact: '7', errand: 'errand:4', turn: '3/30', bench: '4/9',
};
const line = (extra: object) => ({ key: 't1', author: 'ashley', text: 'See [the page](https://example.org/x).', at: '2026-12-01T10:00:00Z', turn: 1, ...extra });
const receipt = { headline: 'Turn on the lamp', detail: null, why: null, bench_id: 4 };
const everything = {
  broughtUp: Object.entries(REFS).map(([kind, ref]) => ({ kind, ref, title: kind === 'web' ? 'A page' : null })),
  searched: [{ find_source: 'memory', found_count: 2, missed: false }], agree: 3, continuedOn: undefined,
  receipts: { ran: [], held: [receipt], changed: [receipt], proposal_id: 3,
    choice_rows: [{ bench_id: 4, piece_id: 9, name: 'size', label: 'Size', value: 'M', option_values: ['S', 'M'] }] },
};

async function tapAll(root: Node_) {
  for (const button of root.all('button')) button.listeners.Click?.call(button, { type: 'Click', currentTarget: button });
  await wait();
}

test('nothing the kiosk draws, folded or opened, asks a route outside its own', async () => {
  page.controls.value = [{ name: 'lamp', label: 'Lamp', on: true }];
  requests.length = 0;
  for (const kind of PART_KINDS) {
    const root = place();
    page.mountPart(root, kind, page.KIOSK_SOURCES, REFS[kind]);
    await wait();
    await tapAll(root);
  }
  for (const later of [[], [line({ key: 't2', turn: 2 })]]) {
    const root = place();
    page.mountThread(root, { lines: [line(everything), ...later], sources: page.KIOSK_SOURCES });
    await wait();
    await tapAll(root);
    await tapAll(root);
  }
  assert.ok(requests.includes('/api/kiosk/controls/lamp'), `the probe sees a tap's request: ${requests.join()}`);
  assert.deepEqual(requests.filter((url) => !url.startsWith('/api/kiosk/')), []);
});

test('the probe sees a person\'s route when a card is drawn from a person\'s sources', async () => {
  requests.length = 0;
  page.mountPart(place(), 'fact', page.PERSON_SOURCES, '7');
  await wait();
  assert.ok(requests.some((url) => url.startsWith('/api/memory/')), requests.join());
});

test('on the kiosk only the web page is drawn, and nothing of one person\'s: no action, no link, no trail', async () => {
  const root = place();
  page.mountThread(root, { lines: [line(everything)], sources: page.KIOSK_SOURCES });
  await wait();
  const html = root.html;
  assert.equal(html.split('class="brought-card"').length, 2, html);
  assert.match(html, /A page.*https:\/\/example\.org\/a/);
  assert.match(html, /Turn on the lamp/, 'what the turn changed still shows');
  assert.doesNotMatch(html, /href=|Agree|No thanks|class="fact-option"|brought-chip|unknown/);
});

test('a turn that cites only a person\'s records, or what the kiosk cannot read, draws no card, chip or box', async () => {
  const broughtUp = everything.broughtUp.filter((item) => item.kind !== 'web');
  for (const later of [[], [line({ key: 't2', turn: 2 })]]) {
    const root = place();
    page.mountThread(root, { lines: [line({ broughtUp }), ...later], sources: page.KIOSK_SOURCES });
    await wait();
    assert.doesNotMatch(root.html, /brought/);
  }
});

test('a card up for its time folds to a chip, and one opened from the chip folds again', async () => {
  const root = place();
  const lines = [line({ broughtUp: everything.broughtUp })];
  page.mountThread(root, { lines, sources: page.KIOSK_SOURCES, foldAfterS: 0.15 });
  await wait();
  assert.doesNotMatch(root.html, /brought-chip/);
  await wait(250);
  assert.match(root.html, /brought-chip.*Web · example\.org/);
  assert.doesNotMatch(root.html, /brought-card/);
  await tapAll(root);
  assert.match(root.html, /brought-card/);
  await wait(250);
  assert.doesNotMatch(root.html, /brought-card/);
});

test('a signed-in person\'s thread keeps its link and its Agree', async () => {
  const root = place();
  page.mountThread(root, { lines: [line({ receipts: everything.receipts, agree: 3 })], sources: page.PERSON_SOURCES });
  await wait();
  assert.match(root.html, /href="https:\/\/example\.org\/x"/);
  assert.match(root.html, /Agree/);
});

test('the thread stays at its end when its box changes size after the talk was read', async () => {
  const root = place();
  page.mountTalk(root);
  const thread = root.all('div').find((el) => el.attributes.class === 'thread') as Node_ & { scrollTop: number; scrollHeight: number };
  Object.assign(thread, { scrollTop: 0, scrollHeight: 325 });
  resized.get(thread)?.();
  assert.equal(thread.scrollTop, 325);
  page.unmount(root);
  assert.equal(resized.size, 0);
});
