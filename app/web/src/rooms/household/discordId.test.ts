import assert from 'node:assert/strict';
import { test } from 'node:test';
import { looksLikeDiscordId } from './discordId.ts';

test('only 17 to 20 digits is a Discord user id, and a pasted space does not matter', () => {
  assert.equal(looksLikeDiscordId('123456789012345678'), true);
  assert.equal(looksLikeDiscordId(' 123456789012345678 '), true);
  assert.equal(looksLikeDiscordId('1234567890123456'), false);
  assert.equal(looksLikeDiscordId('123456789012345678901'), false);
  assert.equal(looksLikeDiscordId('alana#1234'), false);
});
