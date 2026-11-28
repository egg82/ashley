import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

// The talk and bench models import extensionless siblings and the browser's services, so they are bundled together as the
// client's own build does (one copy of each signal), with the api client replaced by a stand-in that answers the fixture
// bench and writes each message sent to `globalThis.sent`; the rest of the services do nothing.
const none = 'const none = () => {};';
const stubs: [RegExp, string][] = [
  [/api\/client$/, `const none = async () => ({});
    export class ApiError extends Error {}
    export const getBench = async () => globalThis.fixtures.benchOf(5);
    export const getBenchConversation = async () => globalThis.fixtures.talkOf(5);
    export const getBenchPage = async () => ({ turns: [], next: null });
    export const getChat = async () => ({}); export const sendChat = async () => ({}); export const getPast = async () => ({});
    export const getPastPage = async () => ({});
    export const closeBench = none, getBenches = none, getClosedBenches = none, getWorkshopKinds = none, openBench = none, reopenBench = none; export const rememberTurn = async () => ({});
    export const applyCommand = async () => ({ piece_id: null });
    export const runPiece = async () => ({ piece_id: null });
    export const sendOnBench = async (id, body) => { globalThis.sent.push(body); return { body: 'ok', follows: false }; };`],
  [/api\/speech$/, `export const transcribeChat = async () => ({ text: '' }); export const chatVoiceUrl = (id) => '/chat/' + id;`],
  [/api\/turnUndo$/, `export const undoTurn = async () => ({ undone_seqs: [] });`],
  [/session\/live$/, `export const liveUp = { value: true }; export const onResync = () => () => {};
    export const onBenchChanged = () => () => {}; export const onThreadTurn = () => () => {}; export const onTurnFailed = () => () => {};`],
  [/session\/session$/, `export const load = async () => {};`],
  [/shell\/her\/state$/, `${none} export const herAsked = none, herHears = none, herNoReply = none, herReplied = none, herRoomLeft = none,
    herSaidLater = none, herWorking = none, roomReached = none, herVoicePlaying = none, herRemembered = none, herRemembering = none; export const herState = { value: 'idle' };`],
  [/\/motion$/, `export const reduced = () => true; export const motion = { value: "reduced" }; export const pause = async () => {};`],
  [/speech\/talk$/, `export const talk = () => ({ cancel() {} });`],
  [/speech\/voice$/, `${none} export const awaitVoice = none, stopVoice = none, offer = none, voiceRoute = none, owns = () => false;
    export const sounding = { value: false };`],
];
const built = await build({
  stdin: {
    contents: `export * from '../../workshop/model/bench'; export * from '../../workshop/model/pointing';
      export * from '../../workshop/model/talk'; import * as fixtures from '../../../../harness/fixtures'; globalThis.fixtures = fixtures;`,
    resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts',
  },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
  plugins: [{ name: 'stubs', setup(b) {
    b.onResolve({ filter: /.*/ }, (args) => (stubs.some(([re]) => re.test(args.path)) ? { path: args.path, namespace: 'stub', pluginData: args.resolveDir } : undefined));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, (args) => ({ contents: stubs.find(([re]) => re.test(args.path))![1], loader: 'js', resolveDir: args.pluginData as string }));
  } }],
});
const g = globalThis as unknown as { sent: Record<string, unknown>[] };
g.sent = [];
const m = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as
  typeof import('../../workshop/model/bench.ts') & typeof import('../../workshop/model/pointing.ts')
  & typeof import('../../workshop/model/talk.ts');
const { clearPointing, enterBench, enterTalk, leaveBench, leaveTalk, looking, sendTalk, talkState, tapped } = m;

beforeEach(async () => {
  g.sent.length = 0;
  enterBench(1);
  enterTalk(1, 'bench-1');
  for (let i = 0; i < 50 && talkState.value !== 'ready'; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(talkState.value, 'ready');
});

afterEach(() => {
  looking.value = null;
  clearPointing();
  leaveTalk();
  leaveBench();
});

test('a message sent while a piece is open on its own names that piece, each time', async () => {
  looking.value = 2;
  assert.equal(await sendTalk('make this shorter'), null);
  assert.equal(await sendTalk('and again'), null);
  assert.deepEqual(g.sent.map((m) => m.pointing), [2, 2]);
});

test('after Back a message carries no pointing', async () => {
  looking.value = 2;
  await sendTalk('about this');
  looking.value = null;
  await sendTalk('what next?');
  assert.deepEqual(g.sent.map((m) => 'pointing' in m), [true, false]);
});

test('an open piece wins over a piece tapped on the canvas', async () => {
  tapped.value = 3;
  looking.value = 2;
  await sendTalk('this');
  assert.equal(g.sent[0]!.pointing, 2);
});

test('an open piece that left the bench is not named', async () => {
  looking.value = 999;
  await sendTalk('hello');
  assert.ok(!('pointing' in g.sent[0]!));
});
