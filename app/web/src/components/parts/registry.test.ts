// The parts are .tsx, which node cannot import, so the test bundles them with esbuild (already the build's tool) and
// imports the result. Controls and Home hold no hooks, so they are called as functions and their vnode text read.
import assert from 'node:assert/strict';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { signal } from '@preact/signals';
import { build, type Plugin } from 'esbuild';
import { KINDS } from '../../kiosk/layout.ts';
import type { HousePrinter, MemoryFact, Voiceprint } from '../../api/types';
import type { AttentionSource, ControlsSource, FactSource, HomeSource, PersonSource, PrinterSource } from './sources.ts';

// The fact cards the person part draws import the page's motion module, which reads the browser as it loads.
const motionStub: Plugin = {
  name: 'motion-stub',
  setup(b) {
    b.onResolve({ filter: /shell\/motion$/ }, () => ({ path: 'motion', namespace: 'stub' }));
    b.onLoad({ filter: /.*/, namespace: 'stub' }, () => ({ contents: 'export const reduced = () => true; export const pause = async () => {};', loader: 'js' }));
  },
};

const dir = mkdtempSync(join(tmpdir(), 'parts-'));
const outfile = join(dir, 'parts.mjs');
await build({
  stdin: {
    contents: "export * from './registry.tsx'; export * from './Controls.tsx'; export * from './Home.tsx'; export * from './Attention.tsx'; export * from './Printer.tsx'; export * from './Done.tsx'; export * from './Person.tsx'; export * from './Fact.tsx'; export * from './Web.tsx'; export * from './Cited.tsx'; export * from './Enrol.tsx';",
    resolveDir: import.meta.dirname,
    loader: 'ts',
  },
  bundle: true,
  format: 'esm',
  outfile,
  jsx: 'automatic',
  jsxImportSource: 'preact',
  logLevel: 'silent',
  plugins: [motionStub],
});
const parts = await import(pathToFileURL(outfile).href);

interface Node { type?: unknown; props?: { children?: unknown; [k: string]: unknown } }

function textOf(node: unknown): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(textOf).join(' ');
  return textOf((node as Node).props?.children);
}

function find(node: unknown, pick: (n: Node) => boolean, out: Node[] = []): Node[] {
  if (Array.isArray(node)) node.forEach((n) => find(n, pick, out));
  else if (node && typeof node === 'object') {
    if (pick(node as Node)) out.push(node as Node);
    find((node as Node).props?.children, pick, out);
  }
  return out;
}

/** The list the household board draws for `value`. */
function doneList(value: unknown): Node {
  const tree = parts.Done({ source: { done: signal(value) } }) as Node;
  const rows = find(tree, (n) => typeof n.type === 'function' && n.type.name === 'Rows')[0]!;
  return (rows.type as (p: unknown) => Node)(rows.props);
}

test('the household board is a part with no control on it: rows with how an Undo stands, and quiet, unreadable and unread apart', () => {
  assert.ok(KINDS.includes('board'));
  const tree = doneList([{ id: 2, summary: 'Porch light off', at: '2026-01-02T08:00:00Z', undone_how: 'undone' }]);
  assert.match(textOf(tree), /Porch light off/);
  assert.match(String(find(tree, (n) => n.type === 'li')[0]!.props!.class), /undone/);
  assert.equal(find(tree, (n) => n.type === 'button' || n.type === 'a').length, 0);
  assert.equal(find(tree, (n) => typeof n.type === 'function')[0]!.props!.word, 'Undone');
  assert.match(textOf(doneList([])), /Nothing done lately/);
  assert.match(textOf(doneList(null)), /can’t be read/);
  assert.match(textOf(doneList(undefined)), /Reading/);
});

test('on the household board only an undone row is dimmed, and the wait for a yes names nobody', () => {
  const states = ['undoing', 'undone', 'waiting_on_you', 'gone', null];
  const list = doneList(states.map((undone_how, id) => ({ id, summary: 'Porch light off', at: '2026-01-02T08:00:00Z', undone_how })));
  const dimmed = find(list, (n) => n.type === 'li').map((n) => String(n.props!.class).split(' ').includes('undone'));
  assert.deepEqual(dimmed, [false, true, false, false, false]);
  const words = find(list, (n) => typeof n.type === 'function').map((n) => n.props!.word);
  assert.deepEqual(words, ['Undoing…', 'Undone', 'Undo waits on a yes', 'Already gone, nothing undone', null]);
});

function stubControls(pressed: string[] = []): ControlsSource {
  return {
    controls: signal([
      { name: 'lamp', label: 'Lamp', on: true },
      { name: 'fan', label: 'Fan', on: null },
    ]),
    states: signal({ fan: 'done' }),
    press: async (name) => { pressed.push(name); },
  } as ControlsSource;
}

function stubHome(names: readonly string[] | null | undefined): HomeSource {
  return { home: signal(names) };
}

test('controls render from a stub source and a press goes to it', () => {
  const pressed: string[] = [];
  const tree = parts.Controls({ source: stubControls(pressed) });
  const text = textOf(tree);
  assert.match(text, /Lamp.*On/);
  assert.match(text, /Fan.*Done/);
  const buttons = find(tree, (n) => typeof n.props?.onClick === 'function');
  assert.equal(buttons.length, 2);
  (buttons[0]?.props?.onClick as () => void)();
  assert.deepEqual(pressed, ['lamp']);
});

test('controls that could not be read say so, and are not called none set', () => {
  const unread = textOf(parts.Controls({ source: { ...stubControls(), controls: signal(null) } as ControlsSource }));
  assert.match(unread, /couldn't read/);
  assert.doesNotMatch(unread, /none set/);
  const reading = textOf(parts.Controls({ source: { ...stubControls(), controls: signal(undefined) } as ControlsSource }));
  assert.match(reading, /Reading/);
  assert.doesNotMatch(reading, /none set/);
});

function stubAttention(read: AttentionSource['attention']['value']): AttentionSource {
  return { attention: signal(read) };
}

test('needs attention shows an unread part as unknown beside its name, and zero as clear', () => {
  const unread = textOf(parts.Attention({ source: stubAttention({ waiting_on_you: null, printer_faults: 0, house_unreadable: false, fixes: [] }) }));
  assert.match(unread, /Waiting on you.*unknown/);
  assert.doesNotMatch(unread, /Nothing needs you/);
  const clear = textOf(parts.Attention({ source: stubAttention({ waiting_on_you: 0, printer_faults: 0, house_unreadable: false, fixes: [] }) }));
  assert.match(clear, /Nothing needs you/);
  assert.doesNotMatch(clear, /unknown/);
  assert.match(textOf(parts.Attention({ source: stubAttention(undefined) })), /Reading/);
});

test('a row with a fix has its button only on a screen that can run it, and pressing runs that fix', () => {
  const fix = { entity_id: 'lock.back', name: 'Back door', problem: 'unlocked', action: 'lock.lock' } as const;
  const read = { waiting_on_you: 0, printer_faults: 0, house_unreadable: false, fixes: [fix] };
  assert.doesNotMatch(textOf(parts.Attention({ source: stubAttention(read) })), /Lock/);
  const ran: unknown[] = [];
  const source = { ...stubAttention(read), fix: async (f: unknown) => { ran.push(f); } };
  const shown = parts.Attention({ source });
  assert.match(textOf(shown), /Back door is unlocked.*Lock/);
  (find(shown, (n) => n.type === 'button')[0]?.props as { onClick: () => void }).onClick();
  assert.deepEqual(ran, [fix]);
});

test('home hands the source\'s names to the list, which says unknown or nobody otherwise', () => {
  const names = find(parts.Home({ source: stubHome(['Sam', 'Ada']) }), (n) => 'names' in (n.props ?? {}))[0];
  assert.deepEqual(names?.props?.names, ['Sam', 'Ada']);
  assert.match(textOf(parts.HomeNames({ names: ['Sam', 'Ada'] })), /Sam.*Ada/);
  assert.match(textOf(parts.HomeNames({ names: null })), /unknown/);
  assert.match(textOf(parts.HomeNames({ names: [] })), /Nobody home/);
});

function stubPrinter(printers: readonly HousePrinter[] | null | undefined): PrinterSource {
  return { printers: signal(printers), watch: () => () => undefined };
}

const RUNNING: HousePrinter = {
  printer_id: '01P', name: 'Workshop P1S', printer_model: 'P1S', online: true, state: 'RUNNING', print_name: 'benchy.3mf',
  percent: 42.5, minutes_left: 75, layer: 120, layers: 300, problems: ['Nozzle clog'],
};

test('a printer that cannot be read, or is not in the read, is unknown and never idle', () => {
  for (const source of [stubPrinter(null), stubPrinter([RUNNING])]) {
    const text = textOf(parts.PrinterCard({ source, printerId: '02X' }));
    assert.match(text, /unknown/);
    assert.doesNotMatch(text, /Idle/);
  }
  const silent = textOf(parts.PrinterCard({ source: stubPrinter([{ ...RUNNING, state: null, print_name: null, percent: null }]), printerId: '01P' }));
  assert.match(silent, /unknown/);
  assert.doesNotMatch(silent, /Idle/);
  assert.match(textOf(parts.PrinterCard({ source: stubPrinter(undefined), printerId: '01P' })), /Reading/);
});

function stubPerson(facts: readonly MemoryFact[] | null | undefined, prints: readonly Voiceprint[] | null | undefined): PersonSource {
  return {
    facts: signal(facts), prints: signal(prints), name: signal<string | null>('Maya'), read: async () => undefined, owns: (ref) => ref === '7',
    speakers: signal(undefined), enrolment: signal({ step: 'idle' as const }), pickSpeaker: async () => undefined,
    enrolOn: async () => undefined, watchEnrolment: async () => undefined, leaveEnrolment: () => undefined,
  };
}

const both = (source: PersonSource) => [parts.PersonFacts({ source }), parts.PersonPrints({ source })];
const unknownOf = (tree: unknown) => find(tree, (n) => typeof n.props?.what === 'string').map((n) => n.props?.what);

test('a person card that cannot read facts or prints says unknown, and never that she knows nothing', () => {
  const unread = both(stubPerson(null, null));
  assert.deepEqual(unknownOf(unread), ['what she knows', 'your voiceprints']);
  assert.doesNotMatch(textOf(unread), /doesn't know/);
  assert.match(textOf(both(stubPerson(undefined, undefined))), /Reading what she knows.*Reading her voiceprints/);
});

test('the kiosk has no person source, so a person part draws nothing there', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), printer: stubPrinter([]), conversation: () => 'talk' };
  assert.equal(parts.drawPart('person', sources), null);
  assert.equal(parts.drawPart('fact', sources, '7'), null);
});

function stubFacts(facts: readonly MemoryFact[] | null | undefined): FactSource {
  return { facts: signal(facts), watch: () => () => undefined };
}

const FACT = { id: 7, text: 'The spare key is under the blue pot', valid_from: '2026-11-02T10:00:00Z' } as MemoryFact;

test('a fact that cannot be read, or is not among the person\'s facts, is unknown', () => {
  for (const source of [stubFacts(null), stubFacts([FACT])]) {
    const text = textOf(parts.FactCard({ source, factId: '8' }));
    assert.match(text, /unknown/);
    assert.doesNotMatch(text, /spare key/);
  }
  assert.match(textOf(parts.FactCard({ source: stubFacts(undefined), factId: '7' })), /Reading/);
});

test('a person card brought up by a turn draws only for the person it names, and folds to a chip of its own', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), printer: stubPrinter([]),
    person: stubPerson([], []), conversation: () => 'talk' };
  assert.notEqual(parts.drawPart('person', sources, '7'), null);
  assert.equal(parts.drawPart('person', sources, '8'), null);
  assert.equal(parts.chipOf('person', sources, '7'), 'What she knows about you');
});

test('the speaker picker offers each speaker it is given as a button, and picking one enrols on that speaker', () => {
  const picked: number[] = [];
  const source = { ...stubPerson([], []), enrolOn: async (d: { id: number }) => void picked.push(d.id) } as unknown as PersonSource;
  (source.speakers as ReturnType<typeof signal<unknown>>).value = [
    { id: 1, name: 'Kitchen speaker', place: 'kitchen', form: 'satellite' },
    { id: 4, name: 'Hall speaker', place: '', form: 'satellite' },
  ];
  const buttons = find(parts.Picker({ source }), (n) => String(n.props?.class).includes('enrol-speaker'));
  assert.deepEqual(buttons.map((b) => textOf(b)), ['Kitchen speaker (kitchen)', 'Hall speaker']);
  (buttons[1]!.props as unknown as { onClick: () => void }).onClick();
  assert.deepEqual(picked, [4]);
});

test('a cited web page shows its title and address as text, links only https with no referrer, and draws nothing for another scheme', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), printer: stubPrinter(null), conversation: () => null };
  const card = parts.Web({ url: 'https://example.org/lecture/tsp', link: true });
  assert.deepEqual(find(parts.Web({ url: 'https://example.org/lecture/tsp' }), (n) => n.type === 'a'), []);
  const [link] = find(card, (n) => n.type === 'a');
  assert.equal(link?.props?.href, 'https://example.org/lecture/tsp');
  assert.equal(link?.props?.target, '_blank');
  assert.equal(link?.props?.rel, 'noopener noreferrer');
  assert.equal(textOf(link), 'https://example.org/lecture/tsp');
  const hostile = '<img src=x onerror=alert(1)>';
  const titled = parts.Web({ url: 'https://example.org/a', title: hostile });
  assert.match(textOf(titled), /<img src=x onerror=alert\(1\)>/);
  assert.deepEqual(find(titled, (n) => n.type === 'img' || 'dangerouslySetInnerHTML' in (n.props ?? {})), []);
  const plain = parts.Web({ url: 'http://example.org/plain', link: true });
  assert.deepEqual(find(plain, (n) => n.type === 'a'), []);
  assert.match(textOf(plain), /http:\/\/example\.org\/plain/);
  for (const ref of ['javascript:alert(1)', 'ftp://example.org/a', 'not an address', undefined]) {
    assert.equal(parts.Web({ url: ref }), null);
  }
  assert.equal(parts.chipOf('web', sources, 'https://example.org/lecture/tsp'), 'Web · example.org');
});

test('a cited card\'s gone and unread lines differ, and neither shows the record', () => {
  const place = { to: 'bench', bench: 4, piece: 9 };
  const card = (read: unknown) => textOf(parts.CitedView({ read, place, opened: false, onFollow: () => {}, retry: () => {} }));
  assert.match(card('gone'), /result .*is gone/);
  assert.match(card('failed'), /couldn't read that .*result/);
  assert.doesNotMatch(card('failed'), /gone/);
  assert.match(card({ what: 'A result', words: 'Wiring notes', from: 'Shed light', day: 'Dec 1' }), /Wiring notes.*Shed light.*Dec 1.*Open.*result/);
});

test('a screen with no source for them draws no cited turn or bench', () => {
  assert.equal(parts.drawPart('turn', {}, '3/30'), null);
  assert.equal(parts.drawPart('bench', {}, '4'), null);
  assert.equal(parts.chipOf('bench', {}, '4/9'), 'A result');
});
