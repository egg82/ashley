import assert from 'node:assert/strict';
import { test } from 'node:test';
import { areaStatus, herLine, needsYou, type SetupFacts } from './needs.ts';

const signin = (id: string, username = id) => ({ id, username, lastTried: '2026-11-28T09:14:00Z' });

const facts = (over: Partial<SetupFacts> = {}): SetupFacts => ({
  devices: 7, people: 4, connections: 2, signins: [signin('s1', 'kestrel')], ...over,
});

test('an area with something waiting says so in warn, one with nothing says what it holds, one unread says unknown', () => {
  assert.deepEqual(areaStatus('people', facts()), { text: '1 sign-in waiting', tone: 'warn' });
  assert.deepEqual(areaStatus('people', facts({ signins: [] })), { text: '4 people', tone: 'quiet' });
  assert.deepEqual(areaStatus('people', facts({ signins: null })), { text: '4 people', tone: 'quiet' });
  assert.deepEqual(areaStatus('people', facts({ people: null, signins: [] })), { text: 'not read', tone: 'unknown' });
  assert.deepEqual(areaStatus('devices', facts()), { text: '7 devices', tone: 'quiet' });
  assert.deepEqual(areaStatus('devices', facts({ devices: 1 })), { text: '1 device', tone: 'quiet' });
  assert.deepEqual(areaStatus('devices', facts({ devices: null })), { text: 'not read', tone: 'unknown' });
  assert.deepEqual(areaStatus('connections', facts({ connections: 0 })), { text: 'none connected', tone: 'quiet' });
  assert.deepEqual(areaStatus('connections', facts()), { text: '2 connected', tone: 'quiet' });
  assert.deepEqual(areaStatus('connections', facts({ connections: null })), { text: 'not read', tone: 'unknown' });
});

test('sign-ins waiting are counted in the plural when there are several', () => {
  assert.equal(areaStatus('people', facts({ signins: [signin('a'), signin('b')] })).text, '2 sign-ins waiting');
});

test('Needs you holds one row per sign-in waiting, each with the action that opens it', () => {
  const rows = needsYou(facts());
  assert.deepEqual(rows, [{ key: 'signin:s1', kind: 'signin', title: 'kestrel is waiting to be let in', sub: 'sign-in provider', act: 'Let in', path: '/household' }]);
  assert.deepEqual(needsYou(facts({ signins: [] })), []);
  assert.equal(needsYou(facts({ signins: null })), null);
});

test("her line counts the kinds and names them without the rows' words", () => {
  const one = needsYou(facts())!;
  assert.equal(herLine(one), 'One thing needs you: a sign-in to let in.');
  for (const row of one) assert.ok(!herLine(one)!.includes(row.title));
  const three = needsYou(facts({ signins: [signin('a'), signin('b'), signin('c')] }))!;
  assert.equal(herLine(three), 'Three things need you: sign-ins to let in.');
  assert.equal(herLine([]), 'Nothing here needs you.');
});

test('her line is unknown, not "nothing", when what needs a person could not be read', () => {
  assert.equal(herLine(null), null);
});
