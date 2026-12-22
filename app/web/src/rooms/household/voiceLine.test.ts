import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseholdVoice } from '../../api/types.ts';
import { chosenValue, voiceNote, voiceOptions } from './voiceLine.ts';

const willow = { voice_id: 'id-willow', name: 'Willow' };
const river = { voice_id: 'id-river', name: 'River' };
const linden = { voice_id: 'id-linden', name: 'Linden' };
const listed: HouseholdVoice = { chosen_voice: null, shipped_voice: willow, voices: [river, linden], listing: 'listed' };
const unread: HouseholdVoice = { chosen_voice: river, shipped_voice: null, voices: [], listing: 'unreadable' };
const labels = (v: HouseholdVoice) => voiceOptions(v).map((o) => o.label);

test('a listed household offers the shipped voice first, then the provider voices, all by name', () => {
  assert.deepEqual(labels(listed), ['Willow, the voice she came with', 'River', 'Linden']);
  assert.equal(chosenValue(listed), '');
  assert.equal(voiceNote(listed), "These are the speech provider's stock voices.");
});

test('an unreadable list keeps the chosen voice selected and still offers the shipped one', () => {
  assert.equal(chosenValue(unread), 'id-river');
  assert.deepEqual(labels(unread), ['The voice she came with', 'River']);
  assert.equal(voiceNote(unread), "Couldn't read the provider's voices just now. River is still her voice.");
  assert.match(voiceNote({ ...unread, chosen_voice: null }), /She still has the voice she came with/);
});

test('with no provider wired the page says so, and keeps a choice', () => {
  const unwired: HouseholdVoice = { ...unread, listing: 'unwired' };
  assert.match(voiceNote(unwired), /^No speech provider has a key.*River is kept/);
  assert.doesNotMatch(voiceNote({ ...unwired, chosen_voice: null }), /kept/);
});

test('a chosen voice the list no longer holds stays shown, marked', () => {
  const missing: HouseholdVoice = { ...listed, chosen_voice: { voice_id: 'id-ash', name: 'Ash' } };
  assert.deepEqual(labels(missing), ['Willow, the voice she came with', 'Ash (no longer offered)', 'River', 'Linden']);
  assert.match(voiceNote(missing), /no longer offers Ash/);
});

test('a chosen voice that is now the shipped one reads as the shipped one, not as missing', () => {
  const same: HouseholdVoice = { ...listed, chosen_voice: willow };
  assert.equal(chosenValue(same), '');
  assert.equal(labels(same).length, 3);
});
