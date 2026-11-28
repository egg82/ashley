// What a part reads and does, handed in by the shell that draws it: a shell backs these with its own signals and routes,
// so the same part serves the kiosk's cookie routes and a person's session alike.
import type { ReadonlySignal } from '@preact/signals';
import type { HouseAttention, HousePrinter, KioskControl, ListedDevice, MemoryFact, Voiceprint } from '../../api/types';

import type { EnrolState } from './enrolView';

export type ControlState = 'running' | 'done' | 'failed' | 'busy';

export interface ControlsSource {
  /** The controls: null when they could not be read, undefined before they are. */
  controls: ReadonlySignal<readonly KioskControl[] | null | undefined>;
  /** Each control's press state by name; a control not pressed lately has none. */
  states: ReadonlySignal<Readonly<Record<string, ControlState>>>;
  press(name: string): Promise<void>;
}

export interface HomeSource {
  /** Who is home: null when presence cannot say, undefined before it is read. */
  home: ReadonlySignal<readonly string[] | null | undefined>;
}

export interface AttentionSource {
  /** What needs the person: null when none of it could be read, undefined before it is. */
  attention: ReadonlySignal<HouseAttention | null | undefined>;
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
