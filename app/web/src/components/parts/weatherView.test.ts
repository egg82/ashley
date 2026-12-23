// The weather line: what is picked and what could not be read stay apart, rain ahead is named with its time on the
// household's clock, and an old reading is never worded as now.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { STALE_MS, weatherView } from './weatherView.ts';

const READ_AT = Date.UTC(2026, 10, 13, 20, 0);
const hour = (wall_time: string, condition: 'cloudy' | 'rain' | 'snow', rain_chance: number | null = null) =>
  ({ wall_time, temperature: 6, condition, rain_chance });
const read = (over: object = {}) => ({
  connected: true,
  reading: { temperature: 7.4, temperature_unit: '°C' as const, condition: 'partly_cloudy' as const,
    read_at: new Date(READ_AT).toISOString(), hours: [], ...over },
});
const text = (over: object, wording = 'en-GB-u-hc-h23', now = READ_AT) => {
  const view = weatherView(read(over), now, wording);
  return view.state === 'line' ? view.text : view.state;
};

test('nothing picked and an unread glance say nothing, a source that cannot be read says so', () => {
  assert.equal(weatherView(undefined, READ_AT).state, 'none');
  assert.equal(weatherView(null, READ_AT).state, 'none');
  assert.equal(weatherView({ connected: false, reading: null }, READ_AT).state, 'none');
  assert.equal(weatherView({ connected: true, reading: null }, READ_AT).state, 'unknown');
});

test('rain ahead is named at its hour on the household clock, with the chance only where given', () => {
  const hours = [hour('19:00', 'cloudy'), hour('20:00', 'rain', 60), hour('21:00', 'snow')];
  assert.equal(text({ hours }), '7°, rain at 20:00 (60% chance)');
  assert.match(text({ hours }, 'en-US-u-hc-h12'), /^7°, rain at 08:00\sPM \(60% chance\)$/);
  assert.equal(text({ hours: [hour('08:00', 'snow')] }), '7°, snow at 08:00');
});

test('what falls now wins over the hours, and a dry day says the sky', () => {
  assert.equal(text({ condition: 'heavy_rain', hours: [hour('20:00', 'snow')] }), '7°, heavy rain');
  assert.equal(text({ hours: [hour('20:00', 'cloudy', 90)] }), '7°, partly cloudy');
});

test('an unknown condition or temperature is left out', () => {
  assert.equal(text({ condition: null }), '7°');
  assert.equal(text({ temperature: null, temperature_unit: null }), 'partly cloudy');
});

test('an old reading carries its time and forecasts nothing', () => {
  const hours = [hour('22:00', 'rain')];
  const later = text({ hours }, 'en-GB-u-hc-h23', READ_AT + STALE_MS + 1);
  assert.match(later, /^7° at \d\d:\d\d$/);
  assert.equal(text({ hours }, 'en-GB-u-hc-h23', READ_AT + STALE_MS), '7°, rain at 22:00');
});
