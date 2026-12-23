import assert from 'node:assert/strict';
import { test } from 'node:test';
import { listView } from './listView.ts';

const list = { title: 'Shopping', open_items: ['Oat milk'], more_open: 0 };

test('none picked, not connected, unreadable, unread and empty are each their own thing', () => {
  assert.equal(listView(undefined).state, 'reading');
  assert.equal(listView(null).state, 'unknown');
  assert.equal(listView({ state: 'not_picked', list: null }).state, 'not_picked');
  assert.equal(listView({ state: 'not_connected', list: null }).state, 'not_connected');
  assert.equal(listView({ state: 'unknown', list: null }).state, 'unknown');
  assert.deepEqual(listView({ state: 'shown', list: { ...list, open_items: [] } }), { state: 'empty', title: 'Shopping' });
});

test('the items past the bound are counted', () => {
  assert.deepEqual(listView({ state: 'shown', list }), { state: 'items', title: 'Shopping', rows: ['Oat milk'], more: null });
  assert.deepEqual(listView({ state: 'shown', list: { ...list, more_open: 6 } }),
    { state: 'items', title: 'Shopping', rows: ['Oat milk'], more: 'and 6 more' });
});

test('a server older than this page sends no list, which is unreadable and not empty', () => {
  assert.equal(listView({ state: undefined, list: undefined }).state, 'unknown');
});
