// The household's weather in one line. `WeatherLine` is pure of headings, for a surface with its own; `Weather` is the
// piece of a screen. Both draw nothing until a weather source is picked.
import { useNow } from './Clock';
import { weatherView, type WeatherRead } from './weatherView';
import type { WeatherSource } from './sources';

/** `named` says whose line an unreadable one is, on a surface with no heading of its own for it. */
export function WeatherLine({ read, named }: { read: WeatherRead | null | undefined; named?: boolean }) {
  const view = weatherView(read, useNow(60_000).getTime());
  if (view.state === 'none') return null;
  if (view.state === 'unknown') return <p class="meta k-source">{named && 'Weather · '}<span class="unk">can’t be read</span></p>;
  return <p class="k-sky">{view.text}</p>;
}

export function Weather({ source }: { source: WeatherSource }) {
  const read = source.weather.value;
  if (!read?.connected) return null;
  return (
    <section class="k-weather" aria-label="Weather">
      <h2 class="label">Weather</h2>
      <WeatherLine read={read} />
    </section>
  );
}
