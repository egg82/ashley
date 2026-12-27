import assert from 'node:assert/strict';
import { test } from 'node:test';
import { writing } from '../../household/format.ts';
import { agendaView } from './agendaView.ts';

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

test('unread, not connected and nothing on are told apart', () => {
  assert.equal(agendaView(undefined).state, 'reading');
  assert.equal(agendaView(null).state, 'unknown');
  assert.equal(agendaView({ connected: true, events: null }).state, 'unknown');
  assert.equal(agendaView({ connected: false, events: null }).state, 'not_connected');
  assert.equal(agendaView({ connected: true, events: [] }).state, 'clear');
});
