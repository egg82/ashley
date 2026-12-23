// What the panel says about removing a person: what is theirs, when by, and why a change did nothing.
import type { RemovalRefused } from '../../api/removal.ts';
import type { RemovalPreview } from '../../api/types';
import { locale } from '../../household/format.ts';

export const SAID: Record<RemovalRefused | 'failed', string> = {
  yourself: "You can't remove yourself.",
  admin_only: 'Only an admin can do that.',
  not_found: 'That person is not in this household any more.',
  expired: "It's too late to put them back.",
  failed: "That didn't go through. Check the list and try again.",
};

type Count = 'private_chats' | 'projects' | 'own_facts' | 'own_connections' | 'own_reminders' | 'own_watches';

const COUNTED: [Count, string, string][] = [
  ['private_chats', 'chat', 'chats'],
  ['projects', 'project', 'projects'],
  ['own_facts', 'fact she holds privately for them or about them', 'facts she holds privately for them or about them'],
  ['own_connections', 'connection, even if shared with the household', 'connections, any shared with the household included'],
  ['own_reminders', 'reminder still to fire', 'reminders still to fire'],
  ['own_watches', 'watch', 'watches'],
];

/** One line per kind of thing that is theirs; a kind they have none of is left out. */
export function theirs(p: RemovalPreview): string[] {
  return COUNTED.filter(([key]) => p[key] > 0).map(([key, one, many]) => `${p[key]} ${p[key] === 1 ? one : many}`);
}

export function day(at: Date): string {
  return new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'short', year: 'numeric' }).format(at);
}

export function putBackUntil(keepDays: number, now: Date): string {
  const until = new Date(now.getTime() + keepDays * 86_400_000);
  return `You can put them back for ${keepDays} days, until ${day(until)}.`;
}
