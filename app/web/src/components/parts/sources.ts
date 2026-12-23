// What a part reads and does, handed in by the shell that draws it: a shell backs these with its own signals and routes,
// so the same part serves the kiosk's cookie routes and a person's session alike.
import type { ReadonlySignal } from '@preact/signals';
import type { BenchDetail, BenchSummary, ErrandCard, FindResults, HouseAttention, HouseAway, HouseFix, HousePrinter, KioskBoardRow, KioskControl, ListedDevice, MemoryFact, PastConversation, Voiceprint } from '../../api/types';

import type { AgendaRead } from './agendaView';
import type { Answer, Tap } from '../../session/answers';
import type { EnrolState } from './enrolView';
import type { ListRead } from './listView';
import type { WeatherRead } from './weatherView';

export type ControlState = 'running' | 'done' | 'failed' | 'busy';

export interface ControlsSource {
  /** The controls: null when they could not be read, undefined before they are. */
  controls: ReadonlySignal<readonly KioskControl[] | null | undefined>;
  /** Each control's press state by name; a control not pressed lately has none. */
  states: ReadonlySignal<Readonly<Record<string, ControlState>>>;
  press(name: string): Promise<void>;
}

export interface ListSource {
  /** The list picked for the household's screens: null or undefined when the glance it comes with is not read. */
  list: ReadonlySignal<ListRead | null | undefined>;
}

export interface HomeSource {
  /** Who is home: null when presence cannot say, undefined before it is read. */
  home: ReadonlySignal<readonly string[] | null | undefined>;
  /** Who is not, each with the household's zone they are in (null for none): only a person's own screens have it. */
  away?: ReadonlySignal<readonly HouseAway[] | null | undefined>;
}

export interface AgendaSource {
  /** Today's and tomorrow's events: null when the read failed, undefined before it is. */
  agenda: ReadonlySignal<AgendaRead | null | undefined>;
}

export interface WeatherSource {
  /** The household's weather: null or undefined when the glance it comes with is not read. */
  weather: ReadonlySignal<WeatherRead | null | undefined>;
}

export interface DoneSource {
  /** What she did lately that the household may read, newest first: null when it cannot be read, undefined before it is. */
  done: ReadonlySignal<readonly KioskBoardRow[] | null | undefined>;
}

export interface AttentionSource {
  /** What needs the person: null when none of it could be read, undefined before it is. */
  attention: ReadonlySignal<HouseAttention | null | undefined>;
  /** Clears a row by its one safe action: only a person's own screens have it. */
  fix?: (fix: HouseFix) => Promise<void>;
  /** Each fix's press state by entity id. */
  fixStates?: ReadonlySignal<Readonly<Record<string, ControlState>>>;
}

export interface PrinterSource {
  /** The household's printers: null when they cannot be read, undefined before they are. */
  printers: ReadonlySignal<readonly HousePrinter[] | null | undefined>;
  /** Keeps the printers read while a card shows them; returns the stop. */
  watch(): () => void;
}

export interface PersonSource {
  /** What she knows about the person and the household, as `rooms/memory` keeps it: null when it cannot be read,
   * undefined before it is. A fact corrected or forgotten in place changes this list. */
  facts: ReadonlySignal<readonly MemoryFact[] | null | undefined>;
  /** The person's voiceprints, null when they cannot be read, undefined before they are. */
  prints: ReadonlySignal<readonly Voiceprint[] | null | undefined>;
  /** The speakers the voice can be enrolled on: null when they cannot be read, undefined before they are. */
  speakers: ReadonlySignal<readonly ListedDevice[] | null | undefined>;
  /** Where enrolling the person's voice stands, as the server and her prints say. */
  enrolment: ReadonlySignal<EnrolState>;
  /** Opens the speaker picker and reads the speakers. */
  pickSpeaker(): Promise<void>;
  /** Arms `device` to learn the person's voice from its next wakes. */
  enrolOn(device: ListedDevice): Promise<void>;
  /** One look at her prints while a speaker is armed. */
  watchEnrolment(): Promise<void>;
  /** Closes the picker or the enrolment's result. */
  leaveEnrolment(): void;
  /** Reads both again. */
  read(): Promise<void>;
  /** The signed-in person's name, null before the session is read. */
  name: ReadonlySignal<string | null>;
  /** Whether `ref`, the person id a card was brought up with, is the one signed in: a card is never drawn from what
   * someone else's turn showed. */
  owns(ref: string): boolean;
}

export interface FactSource {
  /** The facts the person may read: null when they cannot be read, undefined before they are. */
  facts: ReadonlySignal<readonly MemoryFact[] | null | undefined>;
  /** Keeps the facts read while a card shows one; returns the stop. */
  watch(): () => void;
}

/** Where following a record goes. A bench opens framed on its piece (`piece` null frames the bench); the person card
 * is drawn by the part; a conversation is read by id and shown at its turn; the rest has no place to open. */
export type Destination =
  | { to: 'bench'; bench: number; piece: number | null }
  | { to: 'person' }
  | { to: 'conversation'; conversation: number; turn: number }
  | { to: 'nowhere'; why: string };

export interface FindSource {
  /** What every source keeps that matches `q`; rejects when the route itself cannot be reached. */
  find(q: string): Promise<FindResults>;
  /** Opens a bench where it lives, as the app's own route does, and frames `piece` on it. */
  openBench(bench: number, piece: number | null): void;
  /** Every bench the person has, open and closed; rejects when they cannot be read. */
  benches(): Promise<{ open: readonly BenchSummary[]; closed: readonly BenchSummary[] }>;
  /** Reopens a closed bench; whether it did. */
  reopen(bench: number): Promise<boolean>;
  /** One conversation read whole, to show at a turn. */
  conversation(id: number): Promise<PastConversation>;
  /** The signed-in person's id, the ref their card is drawn by. */
  me(): string;
  /** Asks her in the same words, as an ordinary turn on the person's own thread. */
  ask(words: string): void;
}

/** What the card of a cited turn, bench or piece reads and follows. Each read rejects, with `status` 404 for a record
 * that is not there or not the person's. */
export interface CitedSource extends Pick<FindSource, 'conversation' | 'openBench'> {
  bench(id: number): Promise<BenchDetail>;
}

/** What a pressed action on a card came to: a line to show under it, `alert` when it did not go through. */
export interface ActDone {
  note: string | null;
  alert: boolean;
}

export interface ErrandSource {
  /** The card of the errand `ref` names (`errandView.refOf`): null when it is not the person's or not there; rejects
   * when it cannot be read. */
  read(ref: string): Promise<ErrandCard | null>;
  /** Moves whenever what a card shows may have moved, on the board's own cues; a shown card reads again on it. */
  moved: ReadonlySignal<unknown>;
  /** The live check an open-ended errand is cancelled at, as the board lists it; null once it is not listed. */
  live(ref: string): number | null;
  /** Takes back step `action` (`POST /api/work/actions/{id}/undo`). */
  undo(action: number): Promise<ActDone>;
  /** What each tapped proposal is doing and came to. */
  answers: ReadonlySignal<ReadonlyMap<number, Answer>>;
  /** Agrees to or declines the proposal on errand `errand`'s line. */
  answer(proposal: number, tap: Tap, errand: { ref: string; summary: string }): void;
  /** Ends the errand at its live check `check`, with no confirm: it can be asked again. */
  cancel(check: number): Promise<ActDone>;
  /** Says what she assumed on the open-ended errand whose first check is `errand` is right. */
  confirm(errand: number): Promise<ActDone>;
  /** Answers her in `words`, as an ordinary turn on the person's own thread: a check's question, tapped. */
  ask(words: string): void;
}
