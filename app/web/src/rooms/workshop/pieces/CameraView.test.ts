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
  /** Preact names a listener by the lower-cased event only where the element has the handler's property. */
  onplaying = null;
  constructor(localName: string, nodeType = 1) { super(); this.localName = localName; this.nodeType = nodeType; }
  get firstChild() { return this.childNodes[0] ?? null; }
  get nextSibling() { return this.parentNode?.childNodes[this.parentNode.childNodes.indexOf(this) + 1] ?? null; }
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
  focus() {}
  find(name: string): Node | undefined { return this.localName === name ? this : this.childNodes.map((c) => c.find(name)).find(Boolean); }
}

const peers: { closed: boolean }[] = [];
class Peer {
  closed = false;
  constructor() { peers.push(this); }
  createDataChannel() {}
  addTransceiver() {}
  createOffer() { return new Promise(() => {}); }
  close() { this.closed = true; }
}

/** One per read of the camera: the signal of the card that made it. */
let reads: AbortSignal[] = [];
let offline = false;
Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/', hash: '', origin: 'http://x' },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
  document: Object.assign(new EventTarget(), {
    visibilityState: 'visible', activeElement: null, documentElement: { dataset: {} }, querySelector: () => null,
    createElementNS: (_: string, name: string) => new Node(name), createTextNode: (text: string) => Object.assign(new Node('#text', 3), { data: text }),
  }),
  IntersectionObserver: class {
    tell: (entries: { isIntersecting: boolean }[]) => void;
    constructor(tell: (entries: { isIntersecting: boolean }[]) => void) { this.tell = tell; }
    observe() { queueMicrotask(() => this.tell([{ isIntersecting: true }])); }
    disconnect() {}
  },
  RTCPeerConnection: Peer,
  fetch: async (_: string, { signal }: { signal: AbortSignal }) => {
    reads.push(signal);
    if (offline) throw new TypeError('offline');
    return Response.json({ state: 'live', title: 'Bench', ice_servers: [], again_ms: 5 });
  },
});

const stubs: Record<string, string> = {
  renderers: `import { h } from 'preact'; import { CameraView } from './CameraView.tsx'; export const PieceBody = (p) => h(CameraView, p);`,
  PieceFrame: `export const PieceFrame = (p) => p.children;`,
  PieceMenu: `export const PieceMenu = () => null;`,
  ResultControls: `export const ResultControls = () => null;`,
  VersionChips: `export const VersionChips = () => null;`,
  VersionEdit: `export const VersionEdit = () => null;`,
  KindIcon: `export const KindIcon = () => null;`,
};
const here = fileURLToPath(new URL('.', import.meta.url));
const built = await build({
  stdin: {
    contents: `import { h, render, Fragment } from 'preact';
      import { Results } from '../../chat/Results.tsx';
      import { Large, openLarge, closeLarge } from '../../chat/Large.tsx';
      import { bench, piecesById } from '../../chat/openChat.ts';
      const piece = { id: 5, kind: 'camera', title: 'Bench', body: {}, version_number: 1 };
      export const mount = (root) => {
        bench.value = { bench: { id: 1, closed_at: null }, pieces: [piece], saved: [] };
        render(h(Fragment, {}, h(Results, { ids: [5] }), h(Large, {})), root);
        return () => render(null, root);
      };
      export { openLarge, closeLarge, piecesById, bench };`,
    resolveDir: here, loader: 'ts',
  },
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: new RegExp(`/(${Object.keys(stubs).join('|')})$`) }, (a) => ({ path: a.path.split('/').at(-1)!, namespace: 'stub' }));
    b.onLoad({ filter: /./, namespace: 'stub' }, (a) => ({ contents: stubs[a.path]!, resolveDir: here, loader: 'js' }));
  } }],
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent', jsx: 'automatic', jsxImportSource: 'preact',
  loader: { '.css': 'empty', '.woff2': 'empty', '.woff': 'empty' },
});
const { mount, openLarge, closeLarge } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as {
  mount: (root: object) => () => void;
  openLarge: (id: number) => void;
  closeLarge: () => void;
};

const settle = () => new Promise((done) => setTimeout(done, 200));
/** How many cards are reading now. */
async function reading(): Promise<number> {
  reads = [];
  await settle();
  return new Set(reads.filter((s) => !s.aborted)).size;
}

test('the card under its own large view stops reading, and starts again when the view closes', async (t) => {
  t.after(mount(new Node('div')));
  await settle();
  assert.equal(await reading(), 1);
  openLarge(5);
  await settle();
  assert.equal(await reading(), 1);
  assert.equal(peers.filter((p) => !p.closed).length, 1);
  closeLarge();
  await settle();
  assert.equal(await reading(), 1);
  assert.equal(peers.filter((p) => !p.closed).length, 1);
});

test('a feed that plays is left open by a request that fails in the page', async (t) => {
  const root = new Node('div');
  peers.length = 0;
  offline = false;
  t.after(mount(root));
  await settle();
  root.find('video')!.dispatchEvent(new Event('playing'));
  offline = true;
  reads = [];
  // the next request fails in the page; the card waits its own long while before another
  await settle();
  assert.equal(reads.length, 1);
  assert.deepEqual(peers.map((p) => p.closed), [false]);
});
