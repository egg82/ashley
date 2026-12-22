import assert from 'node:assert/strict';
import { test } from 'node:test';
import { saveVersion } from './versionSave.ts';

const typed = { title: 'Porch light', body: '{"alias": "Porch light", "trigger": []}' };

test('a refused version says the reason the bench gave, having sent the text as typed', async () => {
  let sent: unknown;
  globalThis.fetch = async (_url, init) => {
    sent = JSON.parse(String(init?.body));
    return new Response(JSON.stringify({ code: 'refused', reason: 'bad_automation', seq: 4, detail: 'refused' }), { status: 409 });
  };
  const got = await saveVersion(31, 45, typed, 505);
  assert.deepEqual(sent, typed);
  assert.match('why' in got ? got.why : '', /isn't an automation Home Assistant can read/);
});

test('a version made names the new piece', async () => {
  globalThis.fetch = async () => new Response(JSON.stringify({ seq: 9, piece_id: 46 }), { status: 200 });
  assert.deepEqual(await saveVersion(31, 45, typed, null), { made: 46 });
});
