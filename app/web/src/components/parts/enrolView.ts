// Enrolling the person's voice on a speaker, as the card shows it. The server arms the speaker and says no more;
// whether it heard her is read off her voiceprints, so `settle` is the only thing that moves an enrolment on.
import type { ListedDevice } from '../../api/types';

export type EnrolState =
  | { step: 'idle' }
  | { step: 'picking' }
  | { step: 'arming'; device: ListedDevice }
  | { step: 'armed'; device: ListedDevice; wakes: number; until: number; baseline: number; heard: number }
  | { step: 'done'; device: ListedDevice; wakes: number }
  | { step: 'lapsed'; device: ListedDevice; wakes: number; heard: number }
  | { step: 'refused'; device: ListedDevice | null; why: string };

/** The devices that can hear her: voice satellites only, in the order the household lists them. */
export const speakersOf = (devices: readonly ListedDevice[]): ListedDevice[] => devices.filter((d) => d.form === 'satellite');

export const speakerName = (d: ListedDevice) => (d.place ? `${d.name} (${d.place})` : d.name);

/** Moves an armed enrolment on by what her prints now say: each print past the baseline is a wake heard. */
export function settle(state: EnrolState, printCount: number, now: number): EnrolState {
  if (state.step !== 'armed') return state;
  const heard = Math.max(0, printCount - state.baseline);
  if (heard >= state.wakes) return { step: 'done', device: state.device, wakes: state.wakes };
  if (now >= state.until) return { step: 'lapsed', device: state.device, wakes: state.wakes, heard };
  return heard === state.heard ? state : { ...state, heard };
}

export function refusal(status: number): string {
  if (status === 404) return "That speaker isn't in the household any more.";
  if (status === 409) return 'Only a voice speaker can learn your voice.';
  if (status === 401) return 'You were signed out. Sign in again to enrol.';
  return "Couldn't start enrolling just now. Try again.";
}

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;

/** What to do now, for an armed speaker. */
export function instruction(state: Extract<EnrolState, { step: 'armed' }>): string {
  const left = state.wakes - state.heard;
  return `Say her wake word to ${speakerName(state.device)}, ${state.heard ? `${count(left, 'more time')}` : count(left, 'time')}, in your normal voice.`;
}
