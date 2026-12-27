import assert from 'node:assert/strict';
import { test } from 'node:test';
import { overlaid, type Line } from './overlay.ts';

const at = '2026-10-31T12:00:00Z';
const asked = (working?: boolean): Line => ({ key: 't1', author: 'person', text: 'is it raining', at, turn: 1, working });
const failed = (missed: Line['missed'] = 'unreachable'): Line => ({ ...asked(), key: 'l0', turn: undefined, missed });

test('a send that got no reply is marked, unless that turn is still worked on, and is never shown twice', () => {
  for (const [stored, missed, marks] of [
    [[asked(false)], 'unreachable', ['unreachable']],
    [[asked(true)], 'unreachable', [undefined]],
    [[asked(true)], 'refused', ['refused']],
    [[], 'unreachable', ['unreachable']],
  ] as const) {
    assert.deepEqual(overlaid(stored, { failed: failed(missed), mine: null, hers: null }).map((l) => l.missed), marks);
  }
});
