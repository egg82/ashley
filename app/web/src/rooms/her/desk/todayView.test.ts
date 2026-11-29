import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseGlance } from '../../../api/types';
import { todayView } from './todayView.ts';

const glance = (over: Partial<HouseGlance>): HouseGlance => ({
  home: [],
  away: [],
  needs_attention: { waiting_on_you: 0, printer_faults: 0, house_unreadable: false, fixes: [] },
  calendar: [],
  calendar_connected: true,
  ...over,
});

test("only today's events are listed, timed ones by their time and all-day ones as such", () => {
  const view = todayView(glance({ calendar: [
    { title: 'Dentist', day: 'today', time: '15:30' },
    { title: 'Party', day: 'tomorrow', time: '14:00' },
    { title: 'Bins', day: 'today', time: null },
  ] }));
  assert.deepEqual(view.state === 'events' && view.events.map((e) => [e.at, e.title]), [['15:30', 'Dentist'], ['All day', 'Bins']]);
});

test('no events today reads clear, and an unreadable calendar reads unknown, never clear', () => {
  assert.deepEqual(todayView(glance({ calendar: [{ title: 'Party', day: 'tomorrow', time: null }] })), { state: 'clear' });
  assert.deepEqual(todayView(glance({ calendar: null })), { state: 'unknown' });
  assert.deepEqual(todayView(null), { state: 'unknown' });
});

test('a household with no calendar listed says so, and before the first read says reading', () => {
  assert.deepEqual(todayView(glance({ calendar: null, calendar_connected: false })), { state: 'not_connected' });
  assert.deepEqual(todayView(undefined), { state: 'reading' });
});
