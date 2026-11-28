// How long ago a refused sign-in last tried, as the waiting row says it.
const MIN = 60_000;
const HOUR = 60 * MIN;
const DAY = 24 * HOUR;

function plural(n: number, unit: string): string {
  return `${n} ${unit}${n === 1 ? '' : 's'}`;
}

/** "just now", "14 minutes ago", "3 hours ago", "2 days ago". */
export function triedAgo(iso: string, now: number): string {
  const ms = Math.max(0, now - Date.parse(iso));
  if (ms < MIN) return 'just now';
  if (ms < HOUR) return `${plural(Math.round(ms / MIN), 'minute')} ago`;
  if (ms < DAY) return `${plural(Math.round(ms / HOUR), 'hour')} ago`;
  return `${plural(Math.round(ms / DAY), 'day')} ago`;
}
