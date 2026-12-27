import assert from 'node:assert/strict';
import { test } from 'node:test';
import { momentIn, sayLine } from './moment.ts';

const thursday = new Date('2026-11-12T21:05:00Z');
const us = { locale: 'en-US', clock: '24h' as const };

test('the time and the weekday are the zone\'s, with its offset, and midnight is 0', () => {
  const m = momentIn(thursday, 'America/Denver', us);
  assert.deepEqual([m?.text, m?.offset], ['14:05', 'UTC-07:00']);
  assert.ok(Math.abs((m?.hours ?? 0) - (14 + 5 / 60)) < 1e-9);
  const midnight = momentIn(new Date('2026-11-13T00:00:00Z'), 'UTC', us);
  assert.deepEqual([midnight?.hours, midnight?.offset], [0, 'UTC+00:00']);
  assert.match(sayLine(thursday, 'Asia/Tokyo', { ...us, unit_system: 'metric' }) ?? '', /Friday$/);
});

test('a zone the browser does not know has no time', () => {
  assert.equal(momentIn(thursday, 'Nowhere/Land', us), null);
  assert.equal(sayLine(thursday, 'Nowhere/Land', { ...us, unit_system: 'imperial' }), null);
});
