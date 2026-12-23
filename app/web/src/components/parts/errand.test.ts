// The errand card (`Errand.tsx`): bundled with esbuild as registry.test.ts is. `ErrandCardView` holds no hooks, so it is
// called as a function and its vnode text read; its buttons are `Act`s, whose `run` is called as a press would.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { signal } from '@preact/signals';
import { build, type Plugin } from 'esbuild';
import type { ErrandCard, ErrandCheck } from '../../api/types';
import type { ErrandSource } from './sources.ts';

const motionStub: Plugin = {
  name: 'motion-stub',
  setup(b) {
    b.onResolve({ filter: /shell\/motion$/ }, () => ({ path: 'motion', namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const reduced = () => true; export const pause = async () => {};', loader: 'js' }));
  },
};

const dir = mkdtempSync(join(tmpdir(), 'errand-'));
const outfile = join(dir, 'errand.mjs');
await build({
  stdin: { contents: "export * from './Errand.tsx'; export * from './TapButtons.tsx'; export * from './registry.tsx'; export * from '../../rooms/her/Choices.tsx';", resolveDir: import.meta.dirname, loader: 'ts' },
  bundle: true, format: 'esm', outfile, jsx: 'automatic', jsxImportSource: 'preact', logLevel: 'silent', plugins: [motionStub],
});
const parts = await import(pathToFileURL(outfile).href);

interface Node { type?: unknown; props?: { children?: unknown; [k: string]: unknown } }

function textOf(node: unknown): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(textOf).join(' ');
  const props = (node as Node).props;
  return [textOf(props?.children), typeof props?.label === 'string' ? props.label : ''].join(' ');
}

function find(node: unknown, pick: (n: Node) => boolean, out: Node[] = []): Node[] {
  if (Array.isArray(node)) node.forEach((n) => find(n, pick, out));
  else if (node && typeof node === 'object') {
    if (pick(node as Node)) out.push(node as Node);
    find((node as Node).props?.children, pick, out);
  }
  return out;
}

const NOW = new Date(2026, 10, 27, 12, 0);
const at = (h: number, m = 0) => new Date(2026, 10, 27, h, m).toISOString();

function check(id: number, over: Partial<ErrandCheck> = {}): ErrandCheck {
  return { id, at: at(7), notes: null, judged_quiet: false, told: false, errand_steps: [], brought_up: [], ...over };
}

const CARD: ErrandCard = {
  kind: 'open_errand', id: 41, asked_words: 'see what you can do to help me wake up', understood: 'Help Maya wake up on time',
  until_local: '2026-11-28T17:00', earlier_pruned: false, errand_steps: [],
  assumed: [{ said: 'wake up', taken_as: 'up by 6:45 on weekdays' }, { said: 'the lights', taken_as: 'the bedroom ceiling light' }],
  errand_checks: [
    check(41, { judged_quiet: true, at: at(6) }), check(42, { judged_quiet: true, at: at(6, 30) }),
    check(43, { at: at(7), told: true, notes: 'see if the blinds can open too', errand_steps: [
      { id: 70, summary: 'Set the bedroom lights to come up at 6:40', at: at(7, 1), can_undo: true },
      { id: 71, summary: 'Read the alarm on the phone', at: at(7, 2), can_undo: false },
      { id: 72, summary: 'Moved the alarm to 6:45', at: at(7, 3), can_undo: false, undone: { at: at(8), how: 'undone' } },
    ] }),
    check(44, { at: at(18) }),
  ],
  for_you: [
    { id: 90, summary: 'Install the automation "Blinds up at 6:45"', conversation_id: 3, can_tap: true },
    { id: 91, summary: 'Delete the old "Lights at 7" automation', conversation_id: 3, can_tap: false },
  ],
};

function stub(calls: string[] = [], live: number | null = 44): ErrandSource {
  return {
    read: async () => CARD,
    moved: signal(0),
    live: () => live,
    undo: async (id) => { calls.push(`undo ${id}`); return { note: 'Undone', alert: false }; },
    answers: signal(new Map()),
    answer: (id, tap, errand) => { calls.push(`${tap} ${id} on ${errand.ref}: ${errand.summary}`); },
    cancel: async (id) => { calls.push(`cancel ${id}`); return { note: null, alert: false }; },
    confirm: async (id) => { calls.push(`confirm ${id}`); return { note: null, alert: false }; },
    ask: (words: string) => { calls.push(`ask ${words}`); },
  };
}

const view = (card: ErrandCard, source = stub()) => parts.ErrandCardView({ card, source, now: NOW, brought: () => null });
const acts = (tree: unknown) => find(tree, (n) => n.type === parts.Act);

test('the card shows the words that asked, then what she understood and until when', () => {
  const text = textOf(view(CARD));
  assert.match(text, /see what you can do to help me wake up.*Help Maya wake up on time.*Nov 28/);
});

test('words that were not kept read as unknown, never as nothing said', () => {
  const text = textOf(view({ ...CARD, asked_words: null }));
  assert.equal(find(view({ ...CARD, asked_words: null }), (n) => n.props?.class === 'unk').length >= 1, true);
  assert.match(text, /your words weren't kept/);
});

test('quiet checks fold to a count, and the checks the prune took say so', () => {
  assert.match(textOf(view(CARD)), /2 quiet checks/);
  assert.match(textOf(view({ ...CARD, earlier_pruned: true })), /earlier checks not kept/);
  assert.doesNotMatch(textOf(view(CARD)), /earlier checks not kept/);
});

test('each step shows, with Undo only where the actions record offers one, and a taken Undo says how it stands', () => {
  const tree = view(CARD);
  const text = textOf(tree);
  assert.match(text, /Set the bedroom lights.*Read the alarm.*Moved the alarm.*Undone/);
  assert.match(text, /see if the blinds can open too/);
  assert.deepEqual(acts(tree).filter((a) => a.props?.label === 'Undo').length, 1);
});

test('pressing Undo takes back that step through the source', async () => {
  const calls: string[] = [];
  const undo = acts(view(CARD, stub(calls))).find((a) => a.props?.label === 'Undo');
  await (undo?.props?.run as () => Promise<unknown>)();
  assert.deepEqual(calls, ['undo 70']);
});

test('what waits on the person shows Agree and No thanks when a tap can do it, and Reply where she asked otherwise', () => {
  const calls: string[] = [];
  const tree = view(CARD, stub(calls));
  assert.match(textOf(tree), /Blinds up at 6:45.*Lights at 7.*Reply to her where she asked/);
  const taps = find(tree, (n) => n.type === parts.TapButtons);
  assert.equal(taps.length, 1);
  (taps[0]?.props?.answer as (tap: string) => void)('decline');
  assert.deepEqual(calls, ['decline 90 on open_errand:41: Install the automation "Blinds up at 6:45"']);
});

test("a waiting line's buttons read her names where she gave them, and the usual words where not", () => {
  const card = { ...CARD, for_you: [{ id: 90, summary: 'Water the ferns', conversation_id: 3, can_tap: true, yes_label: 'Aye', no_label: 'Nay' }] };
  const [tap] = find(view(card), (n) => n.type === parts.TapButtons);
  assert.match(textOf(parts.TapButtons(tap?.props)), /^\s*Aye\s+Nay\s*$/);
  assert.match(textOf(parts.TapButtons({ working: null, answer: () => {} })), /^\s*Agree\s+No thanks\s*$/);
});

test('a line tapped on this card still says what came of it once the card no longer lists it', () => {
  const said = { working: null, note: 'Dropped', alert: false, settled: true, errand: { ref: 'open_errand:41', summary: 'Water the ferns' } };
  const source = { ...stub(), answers: signal(new Map([[95, said]])) };
  const tree = view({ ...CARD, for_you: [] }, source);
  assert.match(textOf(tree), /Water the ferns.*Dropped/);
  assert.equal(find(tree, (n) => n.type === parts.TapButtons).length, 0);
  assert.doesNotMatch(textOf(tree), /Reply to her/);
  assert.doesNotMatch(textOf(view({ ...CARD, id: 42, for_you: [] }, source)), /Water the ferns/);
});

test('the next check still to come shows as what she is doing', () => {
  assert.match(textOf(view(CARD)), /Next check/);
});

test('Cancel ends the errand at its live check with no confirm, and an ended or one-shot errand has none', async () => {
  const calls: string[] = [];
  const cancel = acts(view(CARD, stub(calls))).filter((a) => a.props?.label === 'Cancel');
  assert.equal(cancel.length, 1);
  await (cancel[0]?.props?.run as () => Promise<unknown>)();
  assert.deepEqual(calls, ['cancel 44']);
  assert.equal(acts(view(CARD, stub([], null))).filter((a) => a.props?.label === 'Cancel').length, 0);
  const once: ErrandCard = { kind: 'errand', id: 9, asked_words: 'find the bin day', state: 'done', errand_checks: [], earlier_pruned: false, for_you: [], told_at: null, errand_steps: [], assumed: [] };
  assert.equal(acts(view(once)).filter((a) => a.props?.label === 'Cancel').length, 0);
  assert.match(textOf(view(once)), /find the bin day.*Done · not told yet/);
});

test('the kiosk has no errand source, so an errand part draws nothing there; it folds to a chip of its kind', () => {
  const sources = { controls: {}, home: {}, attention: {}, printer: {}, conversation: () => 'talk' };
  assert.equal(parts.drawPart('errand', sources, 'open_errand:41'), null);
  assert.notEqual(parts.drawPart('errand', { ...sources, errand: stub() }, 'open_errand:41'), null);
  assert.equal(parts.chipOf('errand', sources, 'open_errand:41'), 'Errand');
});

test('a one-shot errand lists what its run changed, each with the actions record\'s own Undo', async () => {
  const calls: string[] = [];
  const once: ErrandCard = { kind: 'errand', id: 9, asked_words: 'put milk on the list', state: 'done', errand_checks: [], earlier_pruned: false,
    for_you: [], told_at: null, assumed: [], errand_steps: [
      { id: 80, summary: 'Put milk on the Groceries list', at: at(9), can_undo: true },
      { id: 81, summary: 'Read the list', at: at(9, 1), can_undo: false },
    ] };
  const tree = view(once, stub(calls));
  assert.match(textOf(tree), /put milk on the list.*Done.*Put milk on the Groceries list.*Undo.*Done.*Read the list.*Done · not told yet/);
  const undo = acts(tree).filter((a) => a.props?.label === 'Undo');
  assert.equal(undo.length, 1);
  await (undo[0]?.props?.run as () => Promise<unknown>)();
  assert.deepEqual(calls, ['undo 80']);
});

test('a told errand links the chat it was told in, and only when there is one to open', () => {
  const told = (chat_id: number | null): ErrandCard => ({ kind: 'errand', id: 9, asked_words: 'find the bin day', state: 'done', errand_checks: [], earlier_pruned: false,
    for_you: [], errand_steps: [], assumed: [], told_at: at(11, 30), told_in: { channel: 'web', place: null, chat_id } });
  const links = (card: ErrandCard) => find(view(card), (n) => n.type === 'a').map((n) => n.props?.href);
  assert.deepEqual(links(told(12)), ['/chat/12']);
  assert.deepEqual(links(told(null)), []);
});

const guesses = (tree: unknown) => find(tree, (n) => n.props?.class === 'e-guess').map(textOf);

test('what she assumed shows hatched and unconfirmed, each as said and as she took it, with a way to confirm or tell her', async () => {
  const calls: string[] = [];
  const tree = view(CARD, stub(calls));
  assert.deepEqual(guesses(tree).map((g) => g.replace(/\s+/g, ' ').trim()), ['“ wake up ” = up by 6:45 on weekdays', '“ the lights ” = the bedroom ceiling light']);
  assert.match(textOf(tree), /Help Maya wake up on time.*Unconfirmed.*wake up.*Not quite\? Tell her/);
  const right = acts(tree).filter((a) => a.props?.label === "That's right");
  assert.equal(right.length, 1);
  await (right[0]?.props?.run as () => Promise<unknown>)();
  assert.deepEqual(calls, ['confirm 41']);
});

test('once confirmed, what she assumed is no longer offered for confirming and says it was confirmed', () => {
  const tree = view({ ...CARD, assumed_confirmed_at: at(9) });
  assert.match(textOf(tree), /You confirmed.*up by 6:45 on weekdays/);
  assert.doesNotMatch(textOf(tree), /Unconfirmed|Not quite/);
  assert.equal(acts(tree).filter((a) => a.props?.label === "That's right").length, 0);
  assert.equal(find(tree, (n) => typeof n.props?.class === 'string' && (n.props.class as string).includes('confirmed')).length, 1);
});

test('an errand that assumed nothing draws no unconfirmed part at all', () => {
  const tree = view({ ...CARD, assumed: [] });
  assert.equal(guesses(tree).length, 0);
  assert.doesNotMatch(textOf(tree), /Unconfirmed|You confirmed/);
});

const choiceButtons = (tree: unknown) => find(tree, (n) => n.type === parts.Choices);

test("a check's question waits for the person with her line and a button per answer, and a tap answers her in their words", () => {
  const calls: string[] = [];
  const tree = view({ ...CARD, question: { text: 'Tue 4:30 or Thu 9:00?', answer_choices: ['Tue 4:30', 'Thu 9:00'] } }, stub(calls));
  assert.match(textOf(tree), /For you.*Tue 4:30 or Thu 9:00\?/);
  const [choices] = choiceButtons(tree);
  assert.deepEqual(choices?.props?.labels, ['Tue 4:30', 'Thu 9:00']);
  (choices?.props?.answer as (words: string) => void)('Thu 9:00');
  assert.deepEqual(calls, ['ask Thu 9:00']);
});

test('a card with no question waiting draws no answer buttons', () => {
  assert.equal(choiceButtons(view(CARD)).length, 0);
  assert.equal(choiceButtons(view({ ...CARD, question: null })).length, 0);
});
