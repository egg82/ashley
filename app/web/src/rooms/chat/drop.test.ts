import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

Object.assign(globalThis, {
  matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }),
  location: { search: '', pathname: '/chat/5', hash: '', origin: 'http://x' },
  document: { hidden: false, documentElement: { dataset: {} }, querySelector: () => null, addEventListener() {}, removeEventListener() {} },
  addEventListener() {},
  history: { pushState() {}, replaceState() {} },
});

// drop.ts is bundled with the chat store and the chat's file route replaced by stand-ins that record what they are asked.
const stubs: Record<string, string> = {
  './openChat': `export const summary = { value: globalThis.chat };
    export const refresh = async () => { globalThis.refreshes += 1; };
    export const send = async (text, pasted) => { globalThis.sent.push(text); if (pasted !== null) globalThis.pasted.push(pasted); return null; };
    export const isShown = (chat) => globalThis.shown === chat;
    export const sayOnEntering = (chat, text, pasted) => { globalThis.entering.push([chat, text]); if (pasted !== null) globalThis.pasted.push(pasted); };`,
  './chats': `export const loadChats = async () => {};
    export const makeChat = async () => { globalThis.made += 1; return globalThis.newChat; };`,
  '../project/projects': `export const makeChatIn = async (id) => { globalThis.madeIn.push(id); return globalThis.newChat; };
    export const rereadProject = (id) => { globalThis.reread.push(id); };`,
  '../../api/chats': `export const dropFile = async (chat, file) => { globalThis.uploads.push([chat, file.name]); return globalThis.answers.shift(); };
    export const sendInChat = async (chat, body) => { if (globalThis.sendFails) throw new Error('503'); globalThis.sentTo.push([chat, body.text]); };
    export const deleteChat = async (id) => {
      if (globalThis.deleteFails) throw new Error('500');
      globalThis.deleted.push(id);
    };`,
};
const built = await build({
  stdin: { contents: "export * from './drop.ts'; export { typedOn, unsentOn } from '../her/unsent.ts'; export { addedTo, takenOut, trayOn } from '../her/tray.ts'; export { attachedOn, pastedOn, unattachedOn } from '../her/attached.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (args.path in stubs ? { path: args.path, namespace: 'stub' } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs[args.path], loader: 'js' }));
  } }],
});
const g = globalThis as unknown as { chat: { id: number; bench_id: number | null }; sent: string[]; uploads: unknown[]; answers: unknown[]; refreshes: number;
  made: number; madeIn: number[]; reread: number[]; newChat: number | null; entering: unknown[]; deleted: number[]; deleteFails: boolean;
  shown: number; sentTo: unknown[]; sendFails: boolean; pasted: string[] };
g.chat = { id: 5, bench_id: 9 };
const { addedTo, attachedOn, dropInChat, dropInNewChat, dropped, pastedOn, takenOut, trayOn, typedOn, unattachedOn, unsentOn } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./drop') & typeof import('../her/unsent') & typeof import('../her/tray') & typeof import('../her/attached');
const cat = new File(['x'], 'cat.jpg', { type: 'image/jpeg' });

const kept = { status: 200, dropped: { seq: 1, piece_id: 3, bench_id: 9, turn_id: 70 } };
const dog = new File(['y'], 'dog.jpg', { type: 'image/jpeg' });

beforeEach(() => {
  g.sent = [];
  g.shown = 5;
  g.sentTo = [];
  g.sendFails = false;
  g.uploads = [];
  g.answers = [];
  g.refreshes = 0;
  g.made = 0;
  g.madeIn = [];
  g.reread = [];
  g.newChat = 7;
  g.entering = [];
  g.deleted = [];
  g.deleteFails = false;
  g.pasted = [];
  for (const thread of ['person:1:web', 'chat:5', 'chat:7']) {
    for (const h of trayOn(thread)) takenOut(thread, h.file);
    unattachedOn(thread);
  }
  typedOn('person:1:web', '');
  dropped.value = { from: '', working: false, left: null, said: null };
});

test('each file is its own call to the chat, then the chat is read back and the words go in it', async () => {
  g.answers = [kept, kept];
  await dropInChat([cat, dog]);
  assert.deepEqual(g.uploads, [[5, 'cat.jpg'], [5, 'dog.jpg']]);
  assert.equal(g.refreshes, 1);
  assert.deepEqual(g.sent, ['I put this here.']);
  assert.equal(dropped.value.working, false);
  assert.equal(dropped.value.said, null);
});

test('leaving the chat during the upload still sends the words there, and nowhere else', async () => {
  g.answers = [kept];
  typedOn('chat:5', 'Is this the right cat?');
  const done = dropInChat([cat]);
  g.shown = 6;
  await done;
  assert.deepEqual(g.sent, []);
  assert.deepEqual(g.sentTo, [[5, 'Is this the right cat?']]);
  assert.equal(g.refreshes, 0);
  assert.equal(unsentOn('chat:5'), '');
});

test('words that could not be sent after leaving are kept as that chat\'s draft', async () => {
  g.answers = [kept];
  g.sendFails = true;
  typedOn('chat:5', 'Is this the right cat?');
  const done = dropInChat([cat]);
  g.shown = 6;
  await done;
  assert.equal(unsentOn('chat:5'), 'Is this the right cat?');
  typedOn('chat:5', '');
});

test('a chat with no bench yet takes the drop just the same', async () => {
  g.chat.bench_id = null;
  g.answers = [kept];
  await dropInChat([cat]);
  assert.deepEqual(g.uploads, [[5, 'cat.jpg']]);
  g.chat.bench_id = 9;
});

test('a refused file says why and sends nothing', async () => {
  g.answers = [{ status: 413 }];
  await dropInChat([cat]);
  assert.deepEqual(g.sent, []);
  assert.match(dropped.value.said ?? '', /That file is too large/);
});

test('one refused file among kept ones says why and the others still go', async () => {
  g.answers = [{ status: 415 }, kept];
  await dropInChat([cat, dog]);
  assert.equal(g.uploads.length, 2);
  assert.deepEqual(g.sent, ['I put this here.']);
  assert.ok(dropped.value.said);
});

test('a drop outside a chat starts one chat for all its files and leaves the words for that chat', async () => {
  g.answers = [kept, kept];
  assert.equal(await dropInNewChat('person:1:web', [cat, dog]), 7);
  assert.equal(g.made, 1);
  assert.deepEqual(g.uploads, [[7, 'cat.jpg'], [7, 'dog.jpg']]);
  assert.deepEqual(g.entering, [[7, 'I put this here.']]);
  assert.deepEqual(g.deleted, []);
});

test('the words typed beside the files go with them', async () => {
  typedOn('person:1:web', 'what are these');
  g.answers = [kept];
  await dropInNewChat('person:1:web', [cat]);
  assert.deepEqual(g.entering, [[7, 'what are these']]);
  assert.equal(unsentOn('person:1:web'), '');
});

test('a partly refused drop names the refused file and still opens the chat', async () => {
  g.answers = [{ status: 415 }, kept];
  assert.equal(await dropInNewChat('person:1:web', [cat, dog]), 7);
  assert.match(dropped.value.said ?? '', /^cat\.jpg: Not added/);
  assert.doesNotMatch(dropped.value.said ?? '', /dog\.jpg/);
  assert.equal(dropped.value.from, 'chat:7');
});

test('a wholly refused drop deletes the chat it made, keeps the words and says why', async () => {
  typedOn('person:1:web', 'look');
  g.answers = [{ status: 413 }];
  assert.equal(await dropInNewChat('person:1:web', [cat]), null);
  assert.deepEqual(g.deleted, [7]);
  assert.deepEqual(g.entering, []);
  assert.match(dropped.value.said ?? '', /cat\.jpg: .*That file is too large.*No chat was started/);
  assert.equal(unsentOn('person:1:web'), 'look');
});

test('when the empty chat cannot be deleted, it says the chat is still there', async () => {
  g.answers = [{ status: 415 }];
  g.deleteFails = true;
  assert.equal(await dropInNewChat('person:1:web', [cat]), null);
  assert.equal(dropped.value.left, 7);
  assert.match(dropped.value.said ?? '', /still there/);
});

test('no chat made, nothing sent', async () => {
  g.newChat = null;
  assert.equal(await dropInNewChat('person:1:web', [cat]), null);
  assert.deepEqual(g.uploads, []);
});

test('a drop on a project starts one chat in it for all its files', async () => {
  g.answers = [kept, kept];
  assert.equal(await dropInNewChat('project:9', [cat, dog], 9), 7);
  assert.deepEqual([g.madeIn, g.made], [[9], 0]);
  assert.deepEqual(g.uploads, [[7, 'cat.jpg'], [7, 'dog.jpg']]);
  assert.deepEqual(g.entering, [[7, 'I put this here.']]);
  assert.deepEqual(g.reread, [9]);
  assert.equal(dropped.value.from, 'project:9');
});

test('a wholly refused project drop takes its chat back and reads the project again', async () => {
  g.answers = [{ status: 413 }];
  assert.equal(await dropInNewChat('project:9', [cat], 9), null);
  assert.deepEqual(g.deleted, [7]);
  assert.deepEqual(g.reread, [9]);
  assert.equal(dropped.value.from, 'project:9');
  assert.match(dropped.value.said ?? '', /cat\.jpg: .*No chat was started/);
});

const held = (thread: string) => trayOn(thread).map((h) => [h.file.name, h.why === null ? null : h.why.split('.')[0]]);

test('a kept file leaves the chat tray and a refused one stays with why', async () => {
  addedTo('chat:5', [cat, dog]);
  g.answers = [{ status: 415 }, kept];
  await dropInChat([cat, dog]);
  assert.deepEqual(held('chat:5'), [['cat.jpg', 'Not added']]);
  assert.equal(dropped.value.said, null);
});

test('a wholly refused new chat leaves the files in the tray they were in', async () => {
  addedTo('person:1:web', [cat]);
  g.answers = [{ status: 413 }];
  await dropInNewChat('person:1:web', [cat]);
  assert.equal(held('person:1:web').length, 1);
  assert.notEqual(held('person:1:web')[0]![1], null);
  assert.deepEqual([dropped.value.said, dropped.value.left], [null, null]);
});

test('an empty chat that cannot be deleted is still said when the chips give the reasons', async () => {
  addedTo('person:1:web', [cat]);
  g.answers = [{ status: 413 }];
  g.deleteFails = true;
  await dropInNewChat('person:1:web', [cat]);
  assert.equal(dropped.value.said, 'The empty chat it made is still there.');
});

test('a partly refused new chat takes its refused files to that chat', async () => {
  addedTo('person:1:web', [cat, dog]);
  g.answers = [{ status: 415 }, kept];
  await dropInNewChat('person:1:web', [cat, dog]);
  assert.deepEqual([held('person:1:web'), held('chat:7')], [[], [['cat.jpg', 'Not added']]]);
});

for (const [where, thread, go] of [
  ['a chat', 'chat:5', () => dropInChat([cat])],
  ['a new chat', 'person:1:web', () => dropInNewChat('person:1:web', [cat])],
] as const) {
  test(`the paste held beside files goes with the words to ${where}, and stays when nothing is kept`, async () => {
    pastedOn(thread, 'a long paste');
    g.answers = [{ status: 413 }, kept];
    await go();
    assert.deepEqual([g.pasted, attachedOn(thread)], [[], 'a long paste']);
    await go();
    assert.deepEqual([g.pasted, attachedOn(thread)], [['a long paste'], null]);
  });
}

for (const [where, again, thread] of [
  ['the same chat', () => dropInChat([dog]), 'chat:5'],
  ['another page', () => dropInNewChat('person:1:web', [dog]), 'person:1:web'],
] as const) {
  test(`a drop on ${where} while one is uploading is turned away there, and the first still says how it went`, async () => {
    let land = (_: unknown) => {};
    g.answers = [new Promise((r) => (land = r))];
    const first = dropInChat([cat]);
    await again();
    assert.equal(dropped.value.turned, thread);
    assert.deepEqual([g.uploads, g.made], [[[5, 'cat.jpg']], 0]);
    assert.deepEqual([dropped.value.from, dropped.value.working], ['chat:5', true]);
    land({ status: 413 });
    await first;
    assert.equal(dropped.value.turned, undefined);
    assert.match(dropped.value.said ?? '', /^cat\.jpg: .*too large/);
  });
}
