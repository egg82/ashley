import assert from 'node:assert/strict';
import { test } from 'node:test';
import { causeLabel, causeLine } from './cause.ts';

const clock = (when: Date): string => `${when.getUTCHours()}:${String(when.getUTCMinutes()).padStart(2, '0')}`;

test('the classes the detector sends and the asked cause have short labels', () => {
  assert.equal(causeLabel('ring'), 'Rang');
  assert.equal(causeLabel('camera_person'), 'Person seen');
  assert.equal(causeLabel('asked'), 'Asked for');
});

test('a class with no label is shown as itself, never hidden', () => {
  assert.equal(causeLabel('package_seen'), 'package_seen');
  assert.equal(causeLine('package_seen', '2026-11-28T14:02:00Z', clock), 'package_seen · 14:02');
});

test('the line is what raised it and the time', () => {
  assert.equal(causeLine('ring', '2026-11-28T14:02:00Z', clock), 'Rang · 14:02');
});

test('a feed with no time says only what raised it, and one with no cause has no line', () => {
  assert.equal(causeLine('asked', null, clock), 'Asked for');
  assert.equal(causeLine('ring', 'not a time', clock), 'Rang');
  assert.equal(causeLine(null, '2026-11-28T14:02:00Z', clock), null);
  assert.equal(causeLine(null, null, clock), null);
});
