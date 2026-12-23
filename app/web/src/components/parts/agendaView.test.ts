import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { KioskEvent } from '../../api/types';
import { writing } from '../../household/format.ts';
import { agendaView, whenOf } from './agendaView.ts';

test('a time is written on the household clock, and all-day says so', () => {
  writing.value = { locale: 'en-US', clock: '24h' };
  assert.equal(whenOf('16:30'), '16:30');
  assert.equal(whenOf('05:00'), '05:00');
  writing.value = { locale: 'en-US', clock: '12h' };
  assert.equal(whenOf('16:30'), '4:30 PM');
  assert.equal(whenOf(null), 'All day');
});

test("today's events come before tomorrow's, each day in the order given", () => {
  writing.value = { locale: 'en-US', clock: '24h' };
  const events = [
    { title: 'a', day: 'tomorrow', time: '09:00', until_time: null }, { title: 'b', day: 'today', time: null, until_time: null },
    { title: 'c', day: 'today', time: '23:59', until_time: null },
  ] as const;
  const view = agendaView({ connected: true, events });
  assert.deepEqual(view.state === 'events' && view.rows.map((r) => [r.title, r.when]),
    [['b', 'Today · All day'], ['c', 'Today · 23:59'], ['a', 'Tomorrow · 09:00']]);
});

test('an event under way says until when, on the household clock', () => {
  const events = [{ title: 'a', day: 'today', time: null, until_time: '14:00' }, { title: 'b', day: 'today', time: null, until_time: '00:01' }] as const;
  const whens = () => {
    const view = agendaView({ connected: true, events });
    return view.state === 'events' && view.rows.map((r) => r.when);
  };
  writing.value = { locale: 'en-US', clock: '12h' };
  assert.deepEqual(whens(), ['Today · Until 2:00 PM', 'Today · Until 12:01 AM']);
  writing.value = { locale: 'en-US', clock: '24h' };
  assert.deepEqual(whens(), ['Today · Until 14:00', 'Today · Until 00:01']);
});

test('a server older than the page, which says no end, is still read', () => {
  const old = [{ title: 'a', day: 'today', time: '09:00' }] as unknown as KioskEvent[];
  const view = agendaView({ connected: true, events: old });
  assert.deepEqual(view.state === 'events' && view.rows.map((r) => r.when), ['Today · 09:00']);
});

test('unread, not connected and nothing on are told apart', () => {
  assert.equal(agendaView(undefined).state, 'reading');
  assert.equal(agendaView(null).state, 'unknown');
  assert.equal(agendaView({ connected: true, events: null }).state, 'unknown');
  assert.equal(agendaView({ connected: false, events: null }).state, 'not_connected');
  assert.equal(agendaView({ connected: true, events: [] }).state, 'clear');
});
