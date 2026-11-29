// A device's kind and audience in the few words a tile and its detail use.
import type { ListedDevice } from '../../api/types';

const WHO_MARK: Record<ListedDevice['audience'], string> = { owner: "One person's", household: 'Shared', present: "Whoever's there" };

export const whoMark = (a: ListedDevice['audience']): string => WHO_MARK[a];
export const itDoes = (d: ListedDevice): string => (d.medium === 'spoken' ? 'Hears and speaks' : 'Shows text');

export function kindOf(d: ListedDevice): string {
  if (d.form === 'satellite') return 'Voice satellite';
  if (d.form === 'discord_server') return 'Discord server';
  if (d.form === 'house') return 'The house itself';
  if (d.takes_controls) return 'Touch screen';
  return d.medium === 'spoken' ? 'Hears and speaks' : 'Text screen';
}
