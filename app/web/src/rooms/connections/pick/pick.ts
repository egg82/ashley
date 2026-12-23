// What the Discord and house pickers decide: which devices may be the house, whether a pick can be saved, and the words
// for why one was not.
import type { PickRefusal } from '../../../api/connectionDevices';
import type { DiscordChoice, ListedDevice } from '../../../api/types';

/** What the bot sees, as last asked: not read yet, not answering (never an empty list), or the names. */
export type Seen = { state: 'loading' } | { state: 'unknown' } | { state: 'ready'; names: { discord_id: string; name: string }[] };

/** The devices that may be the house: a plain one that does not show touch controls. */
export function houseCandidates(devices: ListedDevice[]): ListedDevice[] {
  return devices.filter((d) => d.form === 'other' && !d.takes_controls);
}

export function houseOf(devices: ListedDevice[]): ListedDevice | null {
  return devices.find((d) => d.form === 'house') ?? null;
}

/** Whether the two picks are both made, from lists that were read, and differ from what is stored. */
export function canSave(server: string, channel: string, channels: Seen, stored: DiscordChoice | null): boolean {
  if (!server || !channel || channels.state !== 'ready' || !channels.names.some((c) => c.discord_id === channel)) return false;
  return stored === null || stored.server_id !== server || stored.home_channel_id !== channel;
}

export function said(why: PickRefusal): string {
  switch (why) {
    case 'admin_only':
      return 'Only an admin can change this.';
    case 'refused':
      return 'That’s no longer available. Reload the page and pick again.';
    case 'unavailable':
      return 'Couldn’t reach it just now. Try again shortly.';
    case 'failed':
      return 'That didn’t save. Try again.';
  }
}
