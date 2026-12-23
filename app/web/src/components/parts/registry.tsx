// The parts a shell arranges, by kind: a Type Object table, the kind's data rather than a class per kind. A shell keeps
// its own grid and arrangement and draws each placed kind through `drawPart`; a part brought up beside her words is
// drawn the same way, with the `ref` her turn named it by (`BroughtUp`).
import type { ComponentChildren } from 'preact';
import { Agenda } from './Agenda';
import { Attention } from './Attention';
import { Cited } from './Cited';
import { Clock } from './Clock';
import { Controls } from './Controls';
import { Done } from './Done';
import { Errand } from './Errand';
import { refOf } from './errandView';
import { Fact, factOf } from './Fact';
import { Find } from './Find';
import { Home } from './Home';
import type { PartKind } from './kinds';
import { Person } from './Person';
import { Printer } from './Printer';
import { Weather } from './Weather';
import { SharedListPart } from './SharedList';
import { Web, webOf } from './Web';
import { printerView } from './printerView';
import type { AgendaSource, AttentionSource, CitedSource, ControlsSource, DoneSource, ErrandSource, FactSource, FindSource, HomeSource, ListSource, PersonSource, PrinterSource, WeatherSource } from './sources';

/** What a shell hands the parts it draws. The conversation is each shell's own surface, so it supplies it. */
export interface PartSources {
  controls: ControlsSource;
  home: HomeSource;
  attention: AttentionSource;
  printer: PrinterSource;
  agenda: AgendaSource;
  weather: WeatherSource;
  /** Only the kiosk has one; a person's board is their own screen. */
  board?: DoneSource;
  /** Only the kiosk has one. */
  todo?: ListSource;
  /** Only a signed-in person's screens have one; the kiosk draws no person part. */
  person?: PersonSource;
  /** Only a signed-in person's screens have one; the kiosk draws no fact part. */
  fact?: FactSource;
  /** Only a signed-in person's screens have one; the kiosk draws no find part. */
  find?: FindSource;
  /** Only a signed-in person's screens have one; the kiosk draws no errand. */
  errand?: ErrandSource;
  /** Only a signed-in person's screens have one; the kiosk draws no cited turn, bench or piece. */
  cited?: CitedSource;
  /** Set where one signed-in person is looking: their lines take their actions there and links lead out of the page.
   * Unset, as on a shared screen, nothing does either. */
  signedIn?: boolean;
  /** Kinds this shell's routes cannot read: a layout draws them as unknown, and beside her words they are not drawn. */
  unread?: readonly PartKind[];
  conversation: () => ComponentChildren;
}

interface PartType {
  draw(sources: PartSources, ref?: string, title?: string | null): ComponentChildren;
  /** The words of the chip a brought-up part folds to; a part that is never brought up has none. */
  chip?(sources: PartSources, ref: string): string;
  /** The source only a signed-in person's screens have, which a brought-up part of this kind needs. */
  from?: 'person' | 'fact' | 'find' | 'errand' | 'cited';
}

export const PARTS: Record<PartKind, PartType> = {
  clock: { draw: () => <Clock /> },
  agenda: { draw: (s) => <Agenda source={s.agenda} /> },
  weather: { draw: (s) => <Weather source={s.weather} /> },
  board: { draw: (s) => (s.board ? <Done source={s.board} /> : null) },
  todo: { draw: (s) => (s.todo ? <SharedListPart source={s.todo} /> : null) },
  home: { draw: (s) => <Home source={s.home} /> },
  controls: { draw: (s) => <Controls source={s.controls} /> },
  attention: { draw: (s) => <Attention source={s.attention} /> },
  printer: {
    draw: (s, ref) => <Printer source={s.printer} printerId={ref ?? ''} />,
    chip: (s, ref) => {
      const name = printerView(s.printer.printers.value, ref).name;
      return name ? `Printer · ${name}` : 'Printer';
    },
  },
  person: {
    from: 'person',
    draw: (s, ref) => (s.person && (ref === undefined || s.person.owns(ref)) ? <Person source={s.person} /> : null),
    chip: () => 'What she knows about you',
  },
  fact: {
    from: 'fact',
    draw: (s, ref) => (s.fact ? <Fact source={s.fact} factId={ref ?? ''} /> : null),
    chip: (s, ref) => {
      const text = s.fact ? factOf(s.fact.facts.value, ref)?.text : undefined;
      return text ? `Remembered · ${text.length > 40 ? `${text.slice(0, 39)}…` : text}` : 'Remembered';
    },
  },
  find: { from: 'find', draw: (s) => (s.find ? <Find source={s.find} card={(ref) => drawPart('person', s, ref)} /> : null) },
  errand: {
    from: 'errand',
    draw: (s, ref) => (s.errand && refOf(ref) ? <Errand source={s.errand} errandRef={ref!} brought={(item) => knownParts([item]).map((b) => (
      <details class="e-cited"><summary class="brought-chip">{chipOf(b.kind, s, b.ref)}</summary>{drawPart(b.kind, s, b.ref, b.title)}</details>
    ))} /> : null),
    chip: () => 'Errand',
  },
  turn: {
    from: 'cited',
    draw: (s, ref) => (s.cited ? <Cited source={s.cited} kind="turn" citedRef={ref ?? ''} /> : null),
    chip: () => 'A past conversation',
  },
  bench: {
    from: 'cited',
    draw: (s, ref) => (s.cited ? <Cited source={s.cited} kind="bench" citedRef={ref ?? ''} /> : null),
    chip: (_s, ref) => (ref.includes('/') ? 'A result' : 'A project'),
  },
  web: {
    draw: (s, ref, title) => <Web url={ref} title={title} link={s.signedIn} />,
    chip: (_s, ref) => `Web · ${webOf(ref)?.site ?? 'page'}`,
  },
  conversation: { draw: (s) => s.conversation() },
};

function typeOf(kind: string): PartType {
  return (PARTS as Record<string, PartType | undefined>)[kind] ?? PARTS.conversation;
}

/** The items brought up beside her words that this page has a part for: a newer server's kind draws nothing. */
export function knownParts<T extends { kind: string }>(items: readonly T[]): T[] {
  return items.filter((item) => Object.hasOwn(PARTS, item.kind));
}

/** The items brought up beside her words that these sources can fill: none of a person's without their source, and none
 * of a kind the shell cannot read. */
export function besideParts<T extends { kind: string }>(items: readonly T[], sources: PartSources): T[] {
  return knownParts(items).filter((item) => {
    const from = typeOf(item.kind).from;
    return (!from || sources[from] !== undefined) && !sources.unread?.includes(item.kind as PartKind);
  });
}

/** The part of `kind`, showing `ref` when it names one; a kind with no part draws the conversation. */
export function drawPart(kind: string, sources: PartSources, ref?: string, title?: string | null): ComponentChildren {
  return typeOf(kind).draw(sources, ref, title);
}

/** The chip a brought-up part of `kind` folds to; its kind alone when the part names no chip. */
export function chipOf(kind: string, sources: PartSources, ref: string): string {
  return typeOf(kind).chip?.(sources, ref) ?? kind;
}
