import assert from 'node:assert/strict';
import { test } from 'node:test';
import { handledAnyway } from './careful.ts';

test('only what she handles with care unlisted says so, so a person lists the rest', () => {
  for (const [domain, device_class, already] of [
    ['lock', null, true], ['alarm_control_panel', null, true], ['cover', 'garage', true], ['switch', 'outlet', true], ['script', null, true],
    ['light', null, false], ['fan', null, false], ['switch', null, false], ['switch', 'switch', false], ['cover', 'blind', false], ['cover', null, false],
  ] as const) assert.equal(handledAnyway({ domain, device_class }), already, `${domain} ${device_class}`);
});
