import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseholdConnection } from '../../../api/types';
import { ageShort, ageText, bandOf, metaOf } from './answered.ts';

const NOW = Date.parse('2026-11-13T08:00:00Z');
const ago = (ms: number) => new Date(NOW - ms).toISOString();
const MIN = 60_000;
const HOUR = 60 * MIN;
const DAY = 24 * HOUR;
const day = (iso: string) => iso.slice(5, 10);
const conn = (over: Partial<HouseholdConnection>): HouseholdConnection => ({
  id: 1, kind: 'sure', label: '', base_url: '', added_by: { id: 1, household_id: 1, name: 'Sam', admin: true }, added_at: ago(9 * DAY),
  checked_at: ago(14 * MIN), personal: false, needs: null, scopes: [], missing_scopes: [], resources: [], can_hand_over: false,
  can_take_back: false, can_change: true, description: '', ...over,
});

test('how long ago it answered is in the unit that fits, and falls in the band of that age', () => {
  for (const [ms, long, short, band] of [
    [5_000, 'just now', 'now', 'today'], [14 * MIN, '14 minutes ago', '14 min ago', 'today'], [HOUR, '1 hour ago', '1 h ago', 'today'],
    [26 * HOUR, '1 day ago', '1 d ago', 'week'], [6 * DAY, '6 days ago', '6 d ago', 'week'], [9 * DAY, '9 days ago', '9 d ago', 'older'],
  ] as const) {
    assert.deepEqual([ageText(ago(ms), NOW), ageShort(ago(ms), NOW), bandOf(ago(ms), NOW)], [long, short, band]);
  }
});

test('a connection says when it last answered, whether it has since it was added, who added it and who holds it', () => {
  const since = metaOf(conn({}), NOW, day);
  assert.deepEqual([since.answeredSince, since.answered, since.holder], [true, 'answered 14 minutes ago', { personal: false, text: 'household' }]);
  assert.match(since.added, /^added by Sam, /);
  const when = ago(2 * DAY);
  const once = metaOf(conn({ added_at: when, checked_at: when, added_by: null }), NOW, day);
  assert.deepEqual([once.answeredSince, once.answered], [false, 'answered once, 2 days ago']);
  assert.match(once.added, /^carried over from her setup, /);
  assert.deepEqual(metaOf(conn({ personal: true }), NOW, day).holder, { personal: true, text: 'Sam alone' });
});
