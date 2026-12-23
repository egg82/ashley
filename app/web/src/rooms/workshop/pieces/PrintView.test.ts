import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

/** Just enough of a DOM for preact to mount into, so the card's effects run. */
class Node extends EventTarget {
  childNodes: Node[] = [];
  parentNode: Node | null = null;
  style = { setProperty() {} };
  nodeType: number;
  localName: string;
  data = '';
  constructor(localName: string, nodeType = 1) { super(); this.localName = localName; this.nodeType = nodeType; }
  get firstChild(): Node | null { return this.childNodes[0] ?? null; }
  get nextSibling(): Node | null { return this.parentNode?.childNodes[this.parentNode.childNodes.indexOf(this) + 1] ?? null; }
  insertBefore(child: Node, before: Node | null) {
    child.parentNode?.removeChild(child);
    this.childNodes.splice(before ? this.childNodes.indexOf(before) : this.childNodes.length, 0, child);
    child.parentNode = this;
    return child;
  }
  appendChild(child: Node) { return this.insertBefore(child, null); }
  removeChild(child: Node) { this.childNodes.splice(this.childNodes.indexOf(child), 1); child.parentNode = null; return child; }
  setAttribute() {}
  removeAttribute() {}
  get text(): string { return this.nodeType === 3 ? this.data : this.childNodes.map((c) => c.text).join(' '); }
}

let scroll: (seen: boolean) => void = () => {};
let reads = 0;
let answer: object = {};
const printer = { printer_id: '1', name: 'Shed', printer_model: null, online: true, state: 'RUNNING', print_name: 'Other words',
  percent: 42, minutes_left: 95, layer: 80, layers: 190, problems: [] };
const shown = (state: string, again_ms: number, more: object = {}) =>
  ({ state, print_name: 'bracket', printer_name: 'Shed', printer: null, ended_at: null, again_ms, ...more });
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
  document: Object.assign(new EventTarget(), {
    visibilityState: 'visible', documentElement: { dataset: {} }, querySelector: () => null,
    createElementNS: (_: string, name: string) => new Node(name), createTextNode: (text: string) => Object.assign(new Node('#text', 3), { data: text }),
  }),
  IntersectionObserver: class {
    constructor(tell: (entries: { isIntersecting: boolean }[]) => void) { scroll = (seen) => tell([{ isIntersecting: seen }]); }
    observe() { queueMicrotask(() => scroll(true)); }
    disconnect() {}
  },
  fetch: async () => { reads += 1; return Response.json(answer); },
});

const here = fileURLToPath(new URL('.', import.meta.url));
const built = await build({
  stdin: {
    contents: `import { h, render } from 'preact';
      import { PrintView } from './PrintView.tsx';
      export const mount = (root) => {
        render(h(PrintView, { bench: 1, piece: { id: 5, body: 'b' } }), root);
        return () => render(null, root);
      };`,
    resolveDir: here, loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { mount } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  mount: (root: object) => () => void;
};

const settle = () => new Promise((done) => setTimeout(done, 100));
async function card(t: { after: (f: () => void) => void }, got: object): Promise<Node> {
  const root = new Node('div');
  answer = got;
  reads = 0;
  t.after(mount(root));
  await settle();
  return root;
}
async function leaveAndReturn() {
  scroll(false);
  await settle();
  scroll(true);
  await settle();
}

test('a print that ended is not read again when its card comes back on screen, and is when opened again', async (t) => {
  await card(t, shown('finished', 0));
  await leaveAndReturn();
  assert.equal(reads, 1);
  await card(t, shown('finished', 0));
  assert.equal(reads, 1);
});

test('a print still waiting is read again when its card comes back on screen, and not while it is off', async (t) => {
  await card(t, shown('queued', 100000));
  scroll(false);
  await settle();
  assert.equal(reads, 1);
  scroll(true);
  await settle();
  assert.equal(reads, 2);
});

test("the printer's numbers are the printer card's, and none are shown without the printer or while it is offline", async (t) => {
  const printing = await card(t, shown('printing', 100000, { printer }));
  assert.match(printing.text, /Printing.*bracket.*42% · 1 h 35 m left · layer 80 \/ 190/);
  const unheard = await card(t, shown('printing', 100000));
  assert.match(unheard.text, /isn't saying how far along/);
  assert.doesNotMatch(unheard.text, /%| left/);
  const offline = await card(t, shown('printing', 100000, { printer: { ...printer, online: false } }));
  assert.match(offline.text, /Offline/);
  assert.doesNotMatch(offline.text, /%| left/);
});
