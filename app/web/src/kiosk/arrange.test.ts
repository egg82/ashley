import assert from 'node:assert/strict';
import { beforeEach, mock, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type * as Arrange from './arrange.ts';
import type * as Drag from './drag.ts';
import type { Layout } from './layout.ts';

// arrange.ts and drag.ts run for real over a stand-in server, kiosk state and grid. A move is answered by
// `globalThis.answer`; a piece's element has the offsets the layout would give it.
const stubs: Record<string, string> = {
  '../api/client': `export class ApiError extends Error { constructor(status) { super(String(status)); this.status = status; } }
    globalThis.ApiError = ApiError;`,
  '../api/kioskArrange': `export const moveKioskPiece = async (body) => { globalThis.sent.push(body); return globalThis.answer(body); };`,
  './state': `import { signal } from '@preact/signals';
    export const layout = signal(null); globalThis.layout = layout;
    export const refresh = async (part) => { globalThis.reads.push(part); };`,
  '../shell/motion': `export const reduced = () => true;`,
  '../../../shell/motion': `export const reduced = () => true;`,
};
const built = await build({
  stdin: { contents: `export * from './arrange.ts'; export * from './drag.ts';`, resolveDir: fileURLToPath(new URL('.', import.meta.url)) },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js',
      resolveDir: fileURLToPath(new URL('../..', import.meta.url)) }));
  } }],
});

interface Pointer { pointerId: number; clientX: number; clientY: number }
const listeners = new Map<string, (e: Pointer) => void>();
const g = globalThis as unknown as {
  sent: unknown[]; reads: string[]; answer: (body: Move) => unknown; layout: { value: Layout | null };
  ApiError: new (status: number) => Error;
};
Object.assign(globalThis, {
  addEventListener: (name: string, fn: (e: Pointer) => void) => listeners.set(name, fn),
  removeEventListener: (name: string) => listeners.delete(name),
});
const ui = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof Arrange & typeof Drag;

interface Move { piece_id: number; order: number; size: string; pinned: boolean }
const piece = (id: number, order: number, pinned = false) =>
  ({ id, kind: id === 2 ? 'conversation' : 'clock', order, size: 'small' as const, pinned, pinned_here: pinned });
const laid = (...placed: ReturnType<typeof piece>[]): Layout => ({ laid_out: true, seq: 1, arrange_idle_s: 60, placed });
const start = () => laid(piece(1, 0), piece(2, 1), piece(3, 2));
const moveOf = (piece_id: number, order: number, pinned: boolean) => ({ piece_id, order, size: 'small', pinned });

/** A grid of 100x100 pieces side by side, the grid itself at the window's origin. */
function grid(...ids: number[]) {
  const els = new Map<number, ReturnType<typeof element>>();
  const root = {
    getBoundingClientRect: () => ({ left: 0, top: 0 }),
    querySelectorAll: () => [...els.values()],
    querySelector: (selector: string) => els.get(Number(/data-piece="(\d+)"/.exec(selector)![1])) ?? null,
  };
  function element(id: number, at: number) {
    const el = {
      dataset: { piece: String(id) } as Record<string, string>, style: { transform: '' }, parentElement: root,
      offsetLeft: at * 100, offsetTop: 0, offsetWidth: 100, offsetHeight: 100,
      getBoundingClientRect: () => ({ left: el.offsetLeft, top: 0 }),
      closest: () => el,
      animate: () => {},
    };
    return el;
  }
  ids.forEach((id, at) => els.set(id, element(id, at)));
  return { els, el: (id: number) => els.get(id)! };
}

const down = (board: ReturnType<typeof grid>, id: number, x: number, y: number) =>
  ui.grab({ button: 0, pointerId: 1, clientX: x, clientY: y, currentTarget: board.el(id) } as unknown as PointerEvent, id);
const fire = (name: string, x: number, y: number) => listeners.get(name)?.({ pointerId: 1, clientX: x, clientY: y });
const settled = () => new Promise((resolve) => setImmediate(resolve));

mock.timers.enable({ apis: ['setTimeout'] });

beforeEach(async () => {
  ui.cancel();
  ui.leave();
  mock.timers.runAll();
  await settled();
  g.sent = [];
  g.reads = [];
  g.layout.value = start();
  g.answer = () => start();
  ui.enter();
});

test('a picked piece put on another takes its place and is pinned there', async () => {
  g.answer = () => laid(piece(3, 0, true), piece(1, 1), piece(2, 2));
  ui.picked.value = 3;
  await ui.moveOnto(3, 1);
  assert.deepEqual(g.sent, [moveOf(3, 0, true)]);
  assert.equal(ui.picked.value, null);
  assert.deepEqual(g.layout.value!.placed.map((p) => p.id), [3, 1, 2]);
});

test('a piece put on itself sends nothing', async () => {
  await ui.moveOnto(3, 3);
  assert.deepEqual(g.sent, []);
});

test('the pin pins where the piece is, and unpins a pinned one', async () => {
  await ui.togglePin(2);
  g.layout.value = laid(piece(1, 0), piece(2, 1, true), piece(3, 2));
  await ui.togglePin(2);
  assert.deepEqual(g.sent, [moveOf(2, 1, true), moveOf(2, 1, false)]);
});

test('a second send while one is on its way is not made', async () => {
  let land = (_: unknown) => {};
  g.answer = () => new Promise((resolve) => (land = resolve));
  const first = ui.togglePin(1);
  assert.equal(ui.saving.value, true);
  await ui.togglePin(2);
  assert.equal(g.sent.length, 1);
  land(start());
  await first;
  assert.equal(ui.saving.value, false);
});

for (const [name, thrown, words, reads] of [
  ['a 409', () => new g.ApiError(409), /went back/, ['layout']],
  ['a 429', () => new g.ApiError(429), /Too many changes/, []],
  ['a lost connection', () => new TypeError('fetch failed'), /Can't reach her/, []],
  ['a 401', () => new g.ApiError(401), /Can't reach her/, ['layout']],
] as const) {
  test(`${name} leaves the piece where it was and says so`, async () => {
    const before = g.layout.value;
    g.answer = () => { throw thrown(); };
    await ui.moveOnto(3, 1);
    assert.equal(g.layout.value, before);
    assert.match(ui.note.value, words);
    assert.deepEqual(g.reads, reads);
    assert.equal(ui.saving.value, false);
    mock.timers.tick(6000);
    assert.equal(ui.note.value, '');
  });
}

test('a refused move onto a pinned piece says the spot is pinned', async () => {
  g.layout.value = laid(piece(1, 0, true), piece(2, 1), piece(3, 2));
  g.answer = () => { throw new g.ApiError(409); };
  await ui.moveOnto(3, 1);
  assert.match(ui.note.value, /spot is pinned/);
});

test('the idle time leaves Arrange, and a touch starts it over', () => {
  ui.picked.value = 2;
  mock.timers.tick(59_000);
  ui.touched();
  mock.timers.tick(59_000);
  assert.equal(ui.arranging.value, true);
  mock.timers.tick(1000);
  assert.equal(ui.arranging.value, false);
  assert.equal(ui.picked.value, null);
});

test('a press that moves less than the slop is a tap', () => {
  const board = grid(1, 2, 3);
  down(board, 3, 250, 50);
  fire('pointermove', 255, 50);
  fire('pointerup', 255, 50);
  assert.equal(ui.wasDrag(), false);
  assert.equal(ui.lifted.value, null);
  assert.equal(board.el(3).style.transform, '');
  assert.deepEqual(g.sent, []);
});

test('a drag follows the pointer, moves the piece where it is dropped, and the click after it picks nothing up', async () => {
  const board = grid(1, 2, 3);
  down(board, 3, 250, 50);
  fire('pointermove', 60, 70);
  assert.equal(ui.lifted.value, 3);
  assert.equal(board.el(3).style.transform, 'translate(-190px, 20px)');
  fire('pointerup', 60, 70);
  assert.equal(ui.wasDrag(), true);
  await settled();
  assert.deepEqual(g.sent, [moveOf(3, 0, true)]);
  assert.equal(ui.lifted.value, null);
  assert.equal(board.el(3).style.transform, '');
  mock.timers.tick(0);
  assert.equal(ui.wasDrag(), false);
});

test('a drag restarts the idle time', () => {
  const board = grid(1, 2, 3);
  mock.timers.tick(59_000);
  down(board, 3, 250, 50);
  fire('pointermove', 60, 50);
  mock.timers.tick(59_000);
  assert.equal(ui.arranging.value, true);
});

test('a piece dropped on nothing goes back', () => {
  const board = grid(1, 2, 3);
  down(board, 3, 250, 50);
  fire('pointermove', 250, 400);
  fire('pointerup', 250, 400);
  assert.deepEqual(g.sent, []);
  assert.equal(ui.lifted.value, null);
  assert.equal(board.el(3).style.transform, '');
});

test('a layout from her mid-drag keeps the piece in the hand and drops it by the slots as they are now', async () => {
  const board = grid(1, 2, 3);
  down(board, 3, 250, 50);
  fire('pointermove', 150, 50);
  // She swaps 1 and 2 and sends 3 to the front.
  g.layout.value = laid(piece(3, 0), piece(2, 1), piece(1, 2));
  board.el(3).offsetLeft = 0;
  board.el(1).offsetLeft = 200;
  ui.follow();
  assert.equal(ui.lifted.value, 3);
  assert.equal(board.el(3).style.transform, 'translate(100px, 0px)');
  fire('pointerup', 250, 50);
  await settled();
  assert.deepEqual(g.sent, [moveOf(3, 2, true)]);
});

test('a piece she removes mid-drag is let go and said so', () => {
  const board = grid(1, 2, 3);
  down(board, 3, 250, 50);
  fire('pointermove', 150, 50);
  board.els.delete(3);
  ui.follow();
  assert.equal(ui.lifted.value, null);
  assert.match(ui.note.value, /took that piece off/);
  assert.equal(listeners.size, 0);
  assert.deepEqual(g.sent, []);
});

for (const [name, stop] of [
  ['the takeover', () => ui.cancel()],
  ['pointercancel', () => fire('pointercancel', 150, 50)],
] as const) {
  test(`${name} cancels a drag and the piece goes back`, () => {
    const board = grid(1, 2, 3);
    down(board, 3, 250, 50);
    fire('pointermove', 50, 50);
    stop();
    assert.equal(ui.lifted.value, null);
    assert.equal(board.el(3).style.transform, '');
    assert.equal(listeners.size, 0);
    assert.deepEqual(g.sent, []);
  });
}
