import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { ask, asking, forgetRemoval, putBack, refused, remove, setShowRemoved, working } from './removal.ts';
import { putBackUntil, theirs } from './removalWords.ts';

const theo = { id: 2, household_id: 1, name: 'Theo', admin: false };
const nothing = {
  private_chats: 0, projects: 0, own_facts: 0, own_connections: 0, own_reminders: 0, own_watches: 0, automations: [],
  proton_mailbox: false, keep_days: 30,
};

let sent: string[] = [];
let rereads = 0;
const reread = async () => void rereads++;
const answers = (status: number, body: unknown) => {
  globalThis.fetch = async (url, init) => {
    sent.push(`${init?.method ?? 'GET'} ${String(url)}`);
    return new Response(status === 204 ? null : JSON.stringify(body), { status });
  };
};

beforeEach(() => {
  forgetRemoval();
  working.value = false;
  sent = [];
  rereads = 0;
});

test('only the kinds they have something of are listed, singular for one', () => {
  assert.deepEqual(theirs(nothing), []);
  assert.deepEqual(theirs({ ...nothing, private_chats: 1, own_watches: 3 }), ['1 chat', '3 watches']);
});

test('until when is the kept days from now, to the minute, and what is erased then is said only of someone with something', () => {
  const now = new Date(2026, 3, 1, 9, 5);
  assert.equal(putBackUntil(30, now, false), 'You can put them back until May 1, 2026, 09:05.');
  assert.equal(putBackUntil(30, now, true),
    'You can put them back until May 1, 2026, 09:05. After that, what is theirs alone is erased for good:');
});

test('a preview that cannot be read is said so, and they can still be removed', async () => {
  answers(503, { code: 'unavailable' });
  await ask(theo, reread);
  assert.equal(asking.value?.preview, 'unread');
  answers(204, null);
  await remove(theo.id, reread);
  assert.deepEqual([asking.value, refused.value, rereads], [null, null, 1]);
});

test('a preview refused because they are gone closes it, says so by their row and reads the list again', async () => {
  answers(404, { code: 'not_found' });
  await ask(theo, reread);
  assert.equal(asking.value, null);
  assert.deepEqual(refused.value, { id: 2, text: 'That person is not in this household any more.' });
  assert.equal(rereads, 1);
});

test('a preview that answers after it was closed does not reopen it', async () => {
  answers(200, nothing);
  const read = ask(theo, reread);
  asking.value = null;
  await read;
  assert.equal(asking.value, null);
});

for (const [status, code, text] of [
  [409, 'yourself', "You can't remove yourself."],
  [403, 'admin_only', 'Only an admin can do that.'],
  [404, 'not_found', 'That person is not in this household any more.'],
  [503, 'unavailable', "That didn't go through. Check the list and try again."],
] as const) {
  test(`a removal refused as ${code} is said in words and the list is read again`, async () => {
    answers(status, { code });
    await remove(theo.id, reread);
    assert.deepEqual(refused.value, { id: 2, text });
    assert.deepEqual([rereads, working.value], [1, false]);
  });
}

test('a put-back past its time says it is too late', async () => {
  answers(409, { code: 'expired' });
  await putBack(theo.id, reread);
  assert.deepEqual(refused.value, { id: 2, text: "It's too late to put them back." });
});

test('a second press while one change is on sends nothing', async () => {
  answers(204, null);
  await Promise.all([remove(theo.id, reread), remove(theo.id, reread)]);
  assert.deepEqual(sent, ['DELETE /api/people/2']);
});

test('with the removed shown, a change reads them again too', async () => {
  answers(200, { removed_people: [] });
  await setShowRemoved(true);
  sent = [];
  await putBack(theo.id, reread);
  assert.deepEqual(sent, ['POST /api/people/2/restore', 'GET /api/people/removed']);
});
