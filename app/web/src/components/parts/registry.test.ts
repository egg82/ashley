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
import { LAYOUT_KINDS, PART_KINDS } from './kinds.ts';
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
    contents: "export * from './registry.tsx'; export * from './Controls.tsx'; export * from './Home.tsx'; export * from './Attention.tsx'; export * from './Printer.tsx'; export * from './Agenda.tsx'; export * from './Weather.tsx'; export * from './Done.tsx'; export * from './Person.tsx'; export * from './Fact.tsx'; export * from './Web.tsx'; export * from './Cited.tsx'; export * from './Enrol.tsx'; export * from './PersonFoot.tsx'; export { Forget } from '../../rooms/memory/VoiceTab.tsx'; export * from '../../rooms/her/Brought.tsx';",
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

test('every kind has a part, and the kiosk layout accepts all but the person\'s', () => {
  assert.deepEqual([...KINDS].sort(), [...LAYOUT_KINDS].sort());
  assert.ok(!KINDS.includes('person'));
  assert.deepEqual(Object.keys(parts.PARTS).sort(), [...PART_KINDS].sort());
  for (const kind of PART_KINDS) assert.equal(typeof parts.PARTS[kind].draw, 'function', kind);
});

test('a kiosk layout may place the agenda, which is drawn from its source', () => {
  assert.ok(KINDS.includes('agenda'));
  const agenda = { agenda: signal({ connected: true, events: [{ title: 'Bins out', day: 'today', time: null, until_time: null }] }) };
  const tree = parts.Agenda({ source: agenda }) as Node;
  const list = find(tree, (n) => n.type === parts.AgendaList)[0]!;
  assert.match(textOf(parts.AgendaList(list.props)), /Bins out.*Today · All day/);
  assert.notEqual(parts.drawPart('agenda', { agenda, conversation: () => 'talk' }), 'talk');
});

test('a kiosk layout may place the weather, which draws nothing until a source is picked', () => {
  assert.ok(KINDS.includes('weather'));
  const picked = { weather: signal({ connected: true, reading: null }) };
  assert.match(textOf(parts.Weather({ source: picked })), /Weather/);
  assert.equal(parts.Weather({ source: { weather: signal({ connected: false, reading: null }) } }), null);
});

test('the household board is a part with no control on it: rows with how an Undo stands, and quiet, unreadable and unread apart', () => {
  assert.ok(KINDS.includes('board'));
  const drawn = (value: unknown) => {
    const tree = parts.Done({ source: { done: signal(value) } }) as Node;
    const rows = find(tree, (n) => typeof n.type === 'function' && n.type.name === 'Rows')[0]!;
    return (rows!.type as (p: unknown) => Node)(rows!.props);
  };
  const tree = drawn([{ id: 2, summary: 'Porch light off', at: '2026-01-02T08:00:00Z', undone_how: 'undone' }]);
  assert.match(textOf(tree), /Porch light off/);
  assert.match(String(find(tree, (n) => n.type === 'li')[0]!.props!.class), /undone/);
  assert.equal(find(tree, (n) => n.type === 'button' || n.type === 'a').length, 0);
  assert.equal(find(tree, (n) => typeof n.type === 'function')[0]!.props!.word, 'Undone');
  assert.match(textOf(drawn([])), /Nothing done lately/);
  assert.match(textOf(drawn(null)), /can’t be read/);
  assert.match(textOf(drawn(undefined)), /Reading/);
});

test('on the household board only an undone row is dimmed, and the wait for a yes names nobody', () => {
  const states = ['undoing', 'undone', 'waiting_on_you', 'gone', null];
  const value = states.map((undone_how, id) => ({ id, summary: 'Porch light off', at: '2026-01-02T08:00:00Z', undone_how }));
  const tree = parts.Done({ source: { done: signal(value) } }) as Node;
  const rows = find(tree, (n) => typeof n.type === 'function' && n.type.name === 'Rows')[0]!;
  const list = (rows.type as (p: unknown) => Node)(rows.props);
  const dimmed = find(list, (n) => n.type === 'li').map((n) => String(n.props!.class).split(' ').includes('undone'));
  assert.deepEqual(dimmed, [false, true, false, false, false]);
  const words = find(list, (n) => typeof n.type === 'function').map((n) => n.props!.word);
  assert.deepEqual(words, ['Undoing…', 'Undone', 'Undo waits on a yes', 'Already gone, nothing undone', null]);
});

test('drawPart draws the conversation for a kind with no part', () => {
  const sources = { controls: stubControls(), home: stubHome(['Sam']), attention: stubAttention(null), conversation: () => 'talk' };
  assert.equal(parts.drawPart('conversation', sources), 'talk');
  assert.equal(parts.drawPart('nope', sources), 'talk');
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

test('controls with none set say so', () => {
  const source = { ...stubControls(), controls: signal([]) } as ControlsSource;
  assert.match(textOf(parts.Controls({ source })), /none set/);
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

test('an away person is listed with their zone, or plain away when they are in none', () => {
  const away = [{ name: 'Iris', place: 'School' }, { name: 'Sam', place: null }];
  assert.match(textOf(parts.HomeNames({ names: ['Ada'], away })), /Ada.*Iris.*School.*Sam.*away/);
  assert.doesNotMatch(textOf(parts.HomeNames({ names: [], away })), /Nobody home/);
  assert.doesNotMatch(textOf(parts.HomeNames({ names: ['Ada'] })), /away/);
});

function stubPrinter(printers: readonly HousePrinter[] | null | undefined): PrinterSource {
  return { printers: signal(printers), watch: () => () => undefined };
}

const RUNNING: HousePrinter = {
  printer_id: '01P', name: 'Workshop P1S', printer_model: 'P1S', online: true, state: 'RUNNING', print_name: 'benchy.3mf',
  percent: 42.5, minutes_left: 75, layer: 120, layers: 300, problems: ['Nozzle clog'],
};

test('a printer card shows the printer its ref names: the print, how far, time left and faults', () => {
  const text = textOf(parts.PrinterCard({ source: stubPrinter([RUNNING]), printerId: '01P' }));
  assert.match(text, /Workshop P1S.*Printing.*benchy\.3mf.*43%.*1 h 15 m left.*layer 120 \/ 300.*Nozzle clog/);
});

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

test('a brought-up item of a kind with no part draws nothing, neither card nor chip', () => {
  const newer = { kind: 'not_a_kind_yet', ref: '9' };
  const printer = { kind: 'printer', ref: '01P' };
  for (const folded of [false, true]) {
    const shell = { printer: stubPrinter([]), conversation: () => null };
    assert.equal(parts.Brought({ items: [newer], sources: shell, folded }), null);
    const drawn = find(parts.Brought({ items: [newer, printer], sources: shell, folded }), (n) => typeof n.props?.class === 'string' && n.props.class.split(' ')[0] === 'brought');
    assert.equal((drawn[0]?.props?.children as unknown[]).length, 1);
  }
  const sources = { errand: {}, conversation: () => 'talk' };
  const { brought } = (parts.drawPart('errand', sources, 'errand:1') as { props: { brought: (item: unknown) => unknown[] } }).props;
  assert.deepEqual(brought(newer), []);
});

test('a brought-up printer folds to a chip named for it, or for its kind when its name is unknown', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), conversation: () => null };
  assert.equal(parts.chipOf('printer', { ...sources, printer: stubPrinter([RUNNING]) }, '01P'), 'Printer · Workshop P1S');
  assert.equal(parts.chipOf('printer', { ...sources, printer: stubPrinter(null) }, '01P'), 'Printer');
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

test('a person card with nothing read back says so, apart from unknown', () => {
  const read = both(stubPerson([], []));
  const text = textOf(read);
  assert.deepEqual(unknownOf(read), []);
  assert.match(text, /doesn't know anything about you yet.*doesn't know your voice/);
  });

test('a person card counts the voiceprints and names the device each was taken on', () => {
  const prints = [{ device: 'Kitchen', enrolled_at: '2026-11-01T10:00:00Z' }, { device: 'Den', enrolled_at: '2026-10-01T10:00:00Z' }];
  assert.match(textOf(parts.PersonCard({ source: stubPerson([], prints) })), /2\s+prints/);
  assert.match(textOf(parts.PersonPrints({ source: stubPerson([], prints) })), /Taken on\s+Den.*Taken on\s+Kitchen/);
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

test('a fact card shows the words of the fact its ref names', () => {
  assert.match(textOf(parts.FactCard({ source: stubFacts([FACT]), factId: '7' })), /Remembered.*spare key is under the blue pot/);
});

test('a fact that cannot be read, or is not among the person\'s facts, is unknown', () => {
  for (const source of [stubFacts(null), stubFacts([FACT])]) {
    const text = textOf(parts.FactCard({ source, factId: '8' }));
    assert.match(text, /unknown/);
    assert.doesNotMatch(text, /spare key/);
  }
  assert.match(textOf(parts.FactCard({ source: stubFacts(undefined), factId: '7' })), /Reading/);
});

test('a cited fact folds to a chip of its words, or of its kind when they are unknown', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), printer: stubPrinter(null), conversation: () => null };
  assert.equal(parts.chipOf('fact', { ...sources, fact: stubFacts([FACT]) }, '7'), 'Remembered · The spare key is under the blue pot');
  assert.equal(parts.chipOf('fact', { ...sources, fact: stubFacts(null) }, '7'), 'Remembered');
});

test('a person card brought up by a turn draws only for the person it names, and folds to a chip of its own', () => {
  const sources = { controls: stubControls(), home: stubHome([]), attention: stubAttention(null), printer: stubPrinter([]),
    person: stubPerson([], []), conversation: () => 'talk' };
  assert.notEqual(parts.drawPart('person', sources, '7'), null);
  assert.equal(parts.drawPart('person', sources, '8'), null);
  assert.equal(parts.chipOf('person', sources, '7'), 'What she knows about you');
});

test('a fact card says the day she learned it the way the rest of the app writes a date', () => {
  assert.match(textOf(parts.FactCard({ source: stubFacts([FACT]), factId: '7' })), /Nov 2(?!\d)/);
  assert.equal(parts.learnedOn('2025-03-09T12:00:00Z', new Date('2026-11-27T12:00:00Z')), 'Mar 9, 2025');
});

test('after forgetting, the voice section has no prints, no forget control, and offers to enrol again', () => {
  const source = stubPerson([], [{ device: 'Kitchen', enrolled_at: '2026-11-27T10:00:00Z' }]);
  const before = parts.PersonPrints({ source });
  assert.match(textOf(before), /Taken on\s+Kitchen/);
  assert.equal(find(before, (n) => n.type === parts.Forget).length, 1);
  (source.prints as ReturnType<typeof signal<readonly Voiceprint[]>>).value = [];
  const after = parts.PersonPrints({ source });
  assert.match(textOf(after), /doesn't know your voice/);
  assert.doesNotMatch(textOf(after), /Taken on/);
  assert.equal(find(after, (n) => n.type === parts.Forget).length, 0);
  assert.equal(find(after, (n) => n.type === parts.Enrol).length, 1);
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

test('a person card is headed by the signed-in name and says what the card is', () => {
  const text = textOf(parts.PersonCard({ source: stubPerson([], []) }));
  assert.match(text, /Maya.*What she knows about you/);
  const unnamed = { ...stubPerson([], []), name: signal<string | null>(null) };
  assert.match(textOf(parts.PersonCard({ source: unnamed })), /What she knows about you/);
});

test('the person card ends in links to where reminders, quiet hours and what she may just do live, on ids that exist', async () => {
  const hrefs = parts.FOOT.map((l: { href: string }) => l.href);
  assert.deepEqual(hrefs, ['/board', '/settings/household#hh-quiet-h', '/settings/household#hh-trust-h']);
  assert.match(textOf(parts.PersonFoot()), /Reminders.*Quiet hours.*What she may just do/);
  assert.equal(find(parts.PersonCard({ source: stubPerson([], []) }), (n) => n.type === parts.PersonFoot).length, 1);
  const { readFileSync } = await import('node:fs');
  const at = (file: string) => readFileSync(new URL(`../../${file}`, import.meta.url), 'utf8');
  assert.match(at('rooms/household/QuietPanel.tsx'), /id="hh-quiet-h"/);
  assert.match(at('rooms/household/TrustPanel.tsx'), /id="hh-trust-h"/);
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
