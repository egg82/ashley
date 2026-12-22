import assert from 'node:assert/strict';
import { test } from 'node:test';
import { redirectFor } from './redirects.ts';

test('each path of the earlier shell goes to its place under Settings, keeping its query and anchor', () => {
  assert.equal(redirectFor('/household', '', ''), '/settings/household');
  assert.equal(redirectFor('/devices', '', '#dv-push-h'), '/settings/devices#dv-push-h');
  assert.equal(redirectFor('/usage', '?w=week', ''), '/settings/usage?w=week');
  assert.equal(redirectFor('/connections', '?link=linked', ''), '/settings/connections?link=linked');
  assert.equal(redirectFor('/connections', '?connect=connected', ''), '/settings/connections?connect=connected');
  assert.equal(redirectFor('/connections/catalogue', '?q=gpt', ''), '/settings/connections/catalogue?q=gpt');
  assert.equal(redirectFor('/connections/', '?link=taken', ''), '/settings/connections?link=taken');
  assert.equal(redirectFor('/settings', '', ''), '/settings/household');
});

test('a path that has not moved, or that only starts like one, stays', () => {
  for (const path of ['/', '/find', '/board', '/settings/devices', '/workshop/3', '/connections/other', '/household/x']) {
    assert.equal(redirectFor(path, '?link=x', ''), null, path);
  }
});
