// What an admin does to another person of the household from their row: forget their voiceprints, map their Discord
// account. Every call goes through here; `said` is what the last one came to, for the row it was made from.
import { signal } from '@preact/signals';
import { forgetVoiceOf, mapDiscord } from '../../api/people';
import type { Outcome } from '../memory/memory';

export type Said = { id: number; text: string; bad: boolean };

/** The row whose tools are open, if any. */
export const opened = signal<number | null>(null);
export const said = signal<Said | null>(null);

const REFUSED = {
  admin_only: 'Only an admin can do that.',
  not_found: 'That person is not in this household any more.',
  taken: 'Another person already has that Discord account. Nothing changed.',
} as const;

export const tell = (id: number, text: string, bad = false): void => void (said.value = { id, text, bad });

export async function forgetTheirVoice(id: number): Promise<Outcome> {
  said.value = null;
  try {
    const got = await forgetVoiceOf(id);
    if (typeof got === 'string') {
      tell(id, REFUSED[got], true);
      return 'gone';
    }
    tell(id, got.deleted === 0 ? 'She held no voiceprints of them.' : `Forgot ${got.deleted} ${got.deleted === 1 ? 'voiceprint' : 'voiceprints'}. She no longer knows their voice.`);
    return 'ok';
  } catch {
    return 'failed';
  }
}

/** True when the account is now theirs, so the field can empty. */
export async function mapTheirDiscord(id: number, discordId: string): Promise<boolean> {
  said.value = null;
  try {
    const got = await mapDiscord(id, discordId.trim());
    if (got) tell(id, REFUSED[got], true);
    else tell(id, 'Mapped. Their DMs to her are theirs now.');
    return got === null;
  } catch {
    tell(id, "That didn't go through. Nothing changed.", true);
    return false;
  }
}
