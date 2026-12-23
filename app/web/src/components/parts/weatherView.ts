// What the weather part says, "7°, rain at 8:00 PM": pure, so it is tested without a page. Nothing picked says nothing,
// a source that cannot be read says so, and an old reading is shown with its time, never as now.
import { locale } from '../../household/format.ts';
import { whenOf } from './agendaView.ts';
import type { KioskWeather } from '../../api/types';

/** The household's weather as a route gave it: `reading` is null when the source picked could not be read. */
export interface WeatherRead {
  connected: boolean;
  reading: KioskWeather | null;
}

export type WeatherView = { state: 'none' } | { state: 'unknown' } | { state: 'line'; text: string };

/** How long a reading is shown as now: many of the glance's polls, so only a screen that stopped reading passes it. */
export const STALE_MS = 15 * 60_000;

type Condition = NonNullable<KioskWeather['condition']>;

const WORDS: Record<Condition, string> = {
  clear: 'clear', partly_cloudy: 'partly cloudy', cloudy: 'cloudy', fog: 'fog', windy: 'windy', rain: 'rain',
  heavy_rain: 'heavy rain', thunderstorm: 'thunderstorms', lightning: 'lightning', sleet: 'sleet', snow: 'snow',
  hail: 'hail', exceptional: 'unusual weather',
};
/** The conditions worth saying ahead of time. */
const WET: ReadonlySet<Condition> = new Set<Condition>(['rain', 'heavy_rain', 'thunderstorm', 'sleet', 'snow', 'hail']);

/** What falls now, else the first of the hours ahead in which something does, else what the sky is doing. */
function skyOf(reading: KioskWeather, wording: string): string | null {
  const { condition } = reading;
  if (condition && WET.has(condition)) return WORDS[condition];
  for (const hour of reading.hours) {
    if (!hour.condition || !WET.has(hour.condition)) continue;
    const chance = hour.rain_chance === null ? '' : ` (${hour.rain_chance}% chance)`;
    return `${WORDS[hour.condition]} at ${whenOf(hour.wall_time, wording)}${chance}`;
  }
  return condition && WORDS[condition];
}

/** `read` is undefined before the glance is read and null when it could not be; neither says whether a source is picked. */
export function weatherView(read: WeatherRead | null | undefined, now: number, wording: string = locale()): WeatherView {
  if (!read?.connected) return { state: 'none' };
  const { reading } = read;
  if (!reading) return { state: 'unknown' };
  const degrees = reading.temperature === null ? null : `${Math.round(reading.temperature).toLocaleString(wording)}°`;
  const readAt = Date.parse(reading.read_at);
  if (now - readAt > STALE_MS) {
    const time = new Date(readAt).toLocaleTimeString(wording, { hour: 'numeric', minute: '2-digit' });
    return { state: 'line', text: `${degrees ?? (reading.condition ? WORDS[reading.condition] : '')} at ${time}` };
  }
  return { state: 'line', text: [degrees, skyOf(reading, wording)].filter(Boolean).join(', ') };
}
