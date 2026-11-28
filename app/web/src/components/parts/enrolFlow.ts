// Enrolling the signed-in person's voice on a speaker: the speakers she can pick from, the enrolment's state, and
// reading her prints while a speaker is armed. The routes are handed in (`session/enrol.ts` binds them), so this runs
// without a server; the pure transitions are `enrolView`'s.
import { signal } from '@preact/signals';
import type { ListedDevice, Voiceprint } from '../../api/types';
import { type EnrolState, refusal, settle, speakersOf } from './enrolView.ts';

export interface EnrolRoutes {
  devices(): Promise<readonly ListedDevice[]>;
  /** Arms a speaker; throws with a `status` when the server refuses. */
  arm(deviceId: number): Promise<{ wakes: number; until: string }>;
  prints(): Promise<readonly Voiceprint[]>;
  /** How many prints are held now, as last read. */
  held(): number;
  keep(prints: readonly Voiceprint[]): void;
}

export function enrolFlow(routes: EnrolRoutes, now: () => number = Date.now) {
  /** The speakers to pick from: null when they could not be read, undefined before they are. */
  const speakers = signal<ListedDevice[] | null | undefined>(undefined);
  const enrolment = signal<EnrolState>({ step: 'idle' });
  return {
    speakers,
    enrolment,
    async pickSpeaker(): Promise<void> {
      enrolment.value = { step: 'picking' };
      speakers.value = undefined;
      try {
        speakers.value = speakersOf(await routes.devices());
      } catch {
        speakers.value = null;
      }
    },
    async enrolOn(device: ListedDevice): Promise<void> {
      enrolment.value = { step: 'arming', device };
      const baseline = routes.held();
      try {
        const armed = await routes.arm(device.id);
        enrolment.value = { step: 'armed', device, wakes: armed.wakes, until: Date.parse(armed.until), baseline, heard: 0 };
      } catch (error) {
        const status = (error as { status?: unknown }).status;
        enrolment.value = { step: 'refused', device, why: refusal(typeof status === 'number' ? status : 0) };
      }
    },
    /** One look at her prints while armed; a read that fails is skipped, and the clock still lapses it. */
    async watchEnrolment(): Promise<void> {
      if (enrolment.value.step !== 'armed') return;
      try {
        routes.keep(await routes.prints());
      } catch {
        // keep what was last read
      }
      enrolment.value = settle(enrolment.value, routes.held(), now());
    },
    leaveEnrolment(): void {
      enrolment.value = { step: 'idle' };
    },
  };
}
