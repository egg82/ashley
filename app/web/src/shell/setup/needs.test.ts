import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionKindInfo, HouseholdConnection, WorkItem } from '../../api/types.ts';
import { standingOf } from '../../rooms/connections/reach/standing.ts';
import { areaStatus, herLine, needsYou, type SetupFacts } from './needs.ts';

const row = (kind: string, target_id: string, title: string, over: Partial<WorkItem> = {}): WorkItem =>
  ({ kind, id: 1, target_id, title, state: 'waiting_on_you', lane: 'waiting', at: '2026-11-28T09:14:00Z', can_tap: false, can_undo: false, repeats: false, ...over }) as WorkItem;
const signin = (target_id: string, name = target_id) => row('signin_waiting', target_id, `${name} is waiting to be let in`);
const hostless = (target_id: string, name = 'Kitchen') => row('satellite_host', target_id, `${name} has no host`);

const CALENDAR = { name: 'calendar', title: 'Calendar', connect: 'oauth' } as ConnectionKindInfo;
const connection = (id: number, needs: HouseholdConnection['needs'] = null): HouseholdConnection =>
  ({ id, kind: 'calendar', label: '', needs, missing_scopes: [], personal: false }) as unknown as HouseholdConnection;
const connected = (...held: HouseholdConnection[]) => ({ held, offered: [CALENDAR] });

const facts = (over: Partial<SetupFacts> = {}): SetupFacts => ({
  devices: 7, people: 4, connections: connected(connection(1), connection(2)), waiting: [signin('s1', 'kestrel')], ...over,
});

test('an area with something waiting says so in warn, one with nothing says what it holds, one unread says unknown', () => {
  assert.deepEqual(areaStatus('people', facts()), { text: '1 sign-in waiting', tone: 'warn' });
  assert.deepEqual(areaStatus('people', facts({ waiting: [] })), { text: '4 people', tone: 'quiet' });
  assert.deepEqual(areaStatus('people', facts({ waiting: null })), { text: '4 people', tone: 'quiet' });
  assert.deepEqual(areaStatus('people', facts({ people: null, waiting: [] })), { text: 'not read', tone: 'unknown' });
  assert.deepEqual(areaStatus('devices', facts()), { text: '7 devices', tone: 'quiet' });
  assert.deepEqual(areaStatus('devices', facts({ devices: 1 })), { text: '1 device', tone: 'quiet' });
  assert.deepEqual(areaStatus('devices', facts({ devices: null })), { text: 'not read', tone: 'unknown' });
  assert.deepEqual(areaStatus('connections', facts({ connections: connected() })), { text: 'none connected', tone: 'quiet' });
  assert.deepEqual(areaStatus('connections', facts()), { text: '2 connected', tone: 'quiet' });
  assert.deepEqual(areaStatus('connections', facts({ connections: null })), { text: 'not read', tone: 'unknown' });
});

test('sign-ins waiting are counted in the plural when there are several', () => {
  assert.equal(areaStatus('people', facts({ waiting: [signin('a'), signin('b')] })).text, '2 sign-ins waiting');
});

test('Needs you holds one row per Set up item in the Waiting on you lane, each with the action that opens its area', () => {
  const rows = needsYou(facts({ waiting: [signin('s1', 'kestrel'), hostless('9')] }));
  assert.deepEqual(rows, [
    { key: 'signin_waiting:s1', kind: 'signin_waiting', title: 'kestrel is waiting to be let in', sub: 'sign-in provider', act: 'Let in', path: '/settings/household' },
    { key: 'satellite_host:9', kind: 'satellite_host', title: 'Kitchen has no host', sub: 'voice satellite', act: 'Set host', path: '/settings/devices' },
  ]);
  assert.deepEqual(needsYou(facts({ waiting: [] })), []);
  assert.equal(needsYou(facts({ waiting: null })), null);
});

test('rows of other kinds in the lane are not Set up needs, and a Set up kind outside the lane is not waiting', () => {
  const other = row('proposal', '', 'Agree to something');
  const quiet = { ...signin('q'), lane: 'doing' } as WorkItem;
  assert.deepEqual(needsYou(facts({ waiting: [other, quiet] })), []);
});

test('a satellite with no host marks the Devices area and her line names it', () => {
  assert.deepEqual(areaStatus('devices', facts({ waiting: [hostless('9')] })), { text: '7 devices · 1 needs a host', tone: 'warn' });
  const rows = needsYou(facts({ waiting: [signin('a'), hostless('9')] }))!;
  assert.equal(herLine(rows), 'Two things need you: a sign-in to let in, a satellite to give a host.');
});

test("her line counts the kinds and names them without the rows' words", () => {
  const one = needsYou(facts())!;
  assert.equal(herLine(one), 'One thing needs you: a sign-in to let in.');
  for (const row of one) assert.ok(!herLine(one)!.includes(row.title));
  const three = needsYou(facts({ waiting: [signin('a'), signin('b'), signin('c')] }))!;
  assert.equal(herLine(three), 'Three things need you: sign-ins to let in.');
  assert.equal(herLine([]), 'Nothing here needs you.');
});

test('her line is unknown, not "nothing", when what needs a person could not be read', () => {
  assert.equal(herLine(null), null);
});

test('Her and Usage say what they hold; Needs you counts the rows, says nothing waiting, or says unread', () => {
  assert.equal(areaStatus('her', facts()).tone, 'quiet');
  assert.equal(areaStatus('usage', facts()).text, 'Calls and spend');
  assert.deepEqual(areaStatus('needs', facts({ waiting: [signin('a'), hostless('b')] })), { text: '2 waiting', tone: 'warn' });
  assert.deepEqual(areaStatus('needs', facts({ waiting: [] })), { text: 'Nothing waiting', tone: 'quiet' });
  assert.deepEqual(areaStatus('needs', facts({ waiting: null })), { text: 'not read', tone: 'unknown' });
});

test('a connection that asks is one row, counted alike by the tab, Needs you and the Connections summary', () => {
  const connections = connected(connection(1), connection(2, 'reconnect'), connection(3, 'reconnect'));
  const f = facts({ connections, waiting: [signin('a')] });
  const rows = needsYou(f)!;
  assert.deepEqual(rows.filter((r) => r.kind === 'connection').map((r) => [r.key, r.sub, r.act, r.path]), [
    ['connection:2', 'Calendar', 'Reconnect', '/settings/connections#needs-you'],
    ['connection:3', 'Calendar', 'Reconnect', '/settings/connections#needs-you'],
  ]);
  assert.deepEqual(areaStatus('connections', f), { text: '2 need you', tone: 'warn' });
  assert.deepEqual(areaStatus('needs', f), { text: '3 waiting', tone: 'warn' });
  assert.equal(standingOf(connections.held, connections.offered).needYou, 2);
  assert.equal(herLine(rows), 'Three things need you: a sign-in to let in, connections to fix.');
});

test('with either read missing, what was found still shows and nothing found stays unknown', () => {
  assert.equal(needsYou(facts({ connections: null, waiting: [] })), null);
  assert.equal(needsYou(facts({ connections: null }))!.length, 1);
  assert.equal(needsYou(facts({ waiting: null, connections: connected(connection(2, 'reconnect')) }))!.length, 1);
  assert.deepEqual(areaStatus('needs', facts({ connections: null, waiting: [] })), { text: 'not read', tone: 'unknown' });
});
