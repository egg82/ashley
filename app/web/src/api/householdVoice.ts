// The voice the signed-in person's household hears her in, and the ones it may choose.
import { ApiError, answer } from './client';
import type { HouseholdVoice, HouseholdVoiceRefused } from './types';

export async function getHouseholdVoice(): Promise<HouseholdVoice> {
  return answer(await fetch('/api/household/voice'), 200, 'GET /api/household/voice');
}

/** Stores the household's voice, null going back to the shipped one; answers it as stored. A 422 answers why nothing was
 * stored. Same-origin JSON. */
export async function putHouseholdVoice(voiceId: string | null): Promise<HouseholdVoice | HouseholdVoiceRefused> {
  const response = await fetch('/api/household/voice', {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ voice_id: voiceId }),
  });
  if (response.status === 422) {
    const refused = (await response.json()) as HouseholdVoiceRefused | { detail: unknown };
    if ('reason' in refused) return refused;
    throw new ApiError(422, 'PUT /api/household/voice');
  }
  return answer(response, 200, 'PUT /api/household/voice');
}
