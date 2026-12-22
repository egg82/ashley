// The household's voice as last read, and what the last save came to.
import { signal } from '@preact/signals';
import { getHouseholdVoice, putHouseholdVoice } from '../../api/householdVoice';
import type { HouseholdVoice } from '../../api/types';

export const voice = signal<HouseholdVoice | null>(null);
export const voiceState = signal<'loading' | 'ready' | 'failed'>('loading');
/** What the last save came to; null when there is nothing to say. */
export const voiceSaid = signal<'saved' | 'not_offered' | 'failed' | null>(null);
export const voiceSaving = signal(false);

export async function loadVoice(): Promise<void> {
  voiceState.value = 'loading';
  try {
    voice.value = await getHouseholdVoice();
    voiceState.value = 'ready';
  } catch {
    voiceState.value = 'failed';
  }
}

/** Saves the choice; null goes back to the shipped voice. A refused one reads the list again. */
export async function saveVoice(voiceId: string | null): Promise<void> {
  voiceSaid.value = null;
  voiceSaving.value = true;
  try {
    const got = await putHouseholdVoice(voiceId);
    if ('reason' in got) {
      voiceSaid.value = got.reason;
      await loadVoice();
    } else {
      voice.value = got;
      voiceSaid.value = 'saved';
    }
  } catch {
    voiceSaid.value = 'failed';
  } finally {
    voiceSaving.value = false;
  }
}
