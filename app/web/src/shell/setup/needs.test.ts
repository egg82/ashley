import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ConnectionKindInfo, HouseholdConnection, WorkItem } from '../../api/types.ts';
import { areaStatus, needsYou, type SetupFacts } from './needs.ts';

const row = (kind: string, target_id: string, title: string, over: Partial<WorkItem> = {}): WorkItem =>
  ({ kind, id: 1, target_id, title, state: 'waiting_on_you', lane: 'waiting', at: '2026-11-28T09:14:00Z', can_tap: false, can_undo: false, repeats: false, ...over }) as WorkItem;
const signin = (target_id: string, name = target_id) => row('signin_waiting', target_id, `${name} is waiting to be let in`);

const CALENDAR = { name: 'calendar', title: 'Calendar', connect: 'oauth' } as ConnectionKindInfo;
const connection = (id: number, needs: HouseholdConnection['needs'] = null): HouseholdConnection =>
  ({ id, kind: 'calendar', label: '', needs, missing_scopes: [], personal: false }) as unknown as HouseholdConnection;
const connected = (...held: HouseholdConnection[]) => ({ held, offered: [CALENDAR] });

const facts = (over: Partial<SetupFacts> = {}): SetupFacts => ({
  devices: 7, people: 4, connections: connected(connection(1), connection(2)), waiting: [signin('s1', 'kestrel')], ...over,
});

test('what was not read is said as not read, never as nothing, and what was found still shows', () => {
  const unread = { text: 'not read', tone: 'unknown' };
  assert.deepEqual(areaStatus('people', facts({ people: null, waiting: [] })), unread);
  assert.deepEqual(areaStatus('devices', facts({ devices: null })), unread);
  assert.deepEqual(areaStatus('connections', facts({ connections: null })), unread);
  assert.deepEqual(areaStatus('needs', facts({ waiting: null })), unread);
  assert.deepEqual(areaStatus('needs', facts({ connections: null, waiting: [] })), unread);
  assert.equal(needsYou(facts({ waiting: null })), null);
  assert.equal(needsYou(facts({ connections: null, waiting: [] })), null);
  assert.equal(needsYou(facts({ connections: null }))!.length, 1);
  assert.equal(needsYou(facts({ waiting: null, connections: connected(connection(2, 'reconnect')) }))!.length, 1);
});
