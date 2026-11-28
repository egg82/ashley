import assert from 'node:assert/strict';
import { test } from 'node:test';
import { blank, ready, requestOf } from './deviceDraft.ts';

test('a device needs a name and a room', () => {
  assert.equal(ready(blank('kitchen')), false);
  assert.equal(ready({ ...blank('  '), name: 'Hall' }), false);
  assert.equal(ready({ ...blank('kitchen'), name: 'Hall' }), true);
});

test('a spoken device opens commands and takes no controls, whatever the box says', () => {
  const asked = requestOf({ ...blank(' kitchen '), name: ' Speaker ', medium: 'spoken', controls: true });
  assert.deepEqual(asked, { name: 'Speaker', place: 'kitchen', audience: 'household', medium: 'spoken', kind: 'command', takes_controls: false, remembered: true });
});

test('a text screen opens chat, and may take controls and stay out of memory', () => {
  const asked = requestOf({ ...blank('hall'), name: 'Tablet', audience: 'present', controls: true, forgotten: true });
  assert.equal(asked.kind, 'chat');
  assert.equal(asked.takes_controls, true);
  assert.equal(asked.remembered, false);
});
