import assert from 'node:assert/strict';
import { test } from 'node:test';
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
  const events = [{ title: 'a', day: 'tomorrow', time: '09:00' }, { title: 'b', day: 'today', time: null }, { title: 'c', day: 'today', time: '23:59' }] as const;
  const view = agendaView({ connected: true, events });
  assert.deepEqual(view.state === 'events' && view.rows.map((r) => [r.title, r.when]),
    [['b', 'Today · All day'], ['c', 'Today · 23:59'], ['a', 'Tomorrow · 09:00']]);
});

test('unread, not connected and nothing on are told apart', () => {
  assert.equal(agendaView(undefined).state, 'reading');
  assert.equal(agendaView(null).state, 'unknown');
  assert.equal(agendaView({ connected: true, events: null }).state, 'unknown');
  assert.equal(agendaView({ connected: false, events: null }).state, 'not_connected');
  assert.equal(agendaView({ connected: true, events: [] }).state, 'clear');
});
