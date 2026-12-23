// The weather cases the harnesses answer a glance with, by `?sky=`: `rain` rain coming with its chance, `nochance` the same
// from a source that gives none, `long` the longest line, `unread` a source that could not be read, `none` nothing picked.
import type { KioskWeather } from '../src/api/types';

const reading = (condition: KioskWeather['condition'], chance: number | null): KioskWeather => ({
  temperature: 7.4, temperature_unit: '°C', condition: 'partly_cloudy', read_at: new Date().toISOString(),
  hours: [{ wall_time: '20:00', temperature: 6, condition, rain_chance: chance }],
});

export const SKIES: Record<string, { connected: boolean; reading: KioskWeather | null }> = {
  rain: { connected: true, reading: reading('rain', 60) },
  nochance: { connected: true, reading: reading('rain', null) },
  long: { connected: true, reading: { ...reading('thunderstorm', 100), temperature: -28.6 } },
  unread: { connected: true, reading: null },
  none: { connected: false, reading: null },
};

/** `sky`'s case as a glance's two fields. */
export function skyOf(sky: string | null) {
  const found = SKIES[sky ?? ''] ?? SKIES.none!;
  return { weather_connected: found.connected, weather: found.reading };
}
