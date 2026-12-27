import assert from 'node:assert/strict';
import { test } from 'node:test';
import { causeLabel, causeLine } from './cause.ts';

const clock = (when: Date): string => `${when.getUTCHours()}:${String(when.getUTCMinutes()).padStart(2, '0')}`;

test('a class with no label is shown as itself, never hidden', () => {
  assert.equal(causeLabel('package_seen'), 'package_seen');
  assert.equal(causeLine('package_seen', '2026-11-28T14:02:00Z', clock), 'package_seen · 14:02');
});
