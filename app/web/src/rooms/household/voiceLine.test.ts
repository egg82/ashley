import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { HouseholdVoice } from '../../api/types.ts';
import { chosenValue, voiceOptions } from './voiceLine.ts';

const willow = { voice_id: 'id-willow', name: 'Willow' };
const river = { voice_id: 'id-river', name: 'River' };
const linden = { voice_id: 'id-linden', name: 'Linden' };
const listed: HouseholdVoice = { chosen_voice: null, shipped_voice: willow, voices: [river, linden], listing: 'listed' };
const unread: HouseholdVoice = { chosen_voice: river, shipped_voice: null, voices: [], listing: 'unreadable' };

test('the chosen voice stays selected and offered when the list was not read or no longer holds it', () => {
  const ash = { voice_id: 'id-ash', name: 'Ash' };
  for (const [v, value, label] of [
    [unread, 'id-river', 'River'],
    [{ ...unread, listing: 'unwired' }, 'id-river', 'River'],
    [{ ...listed, chosen_voice: ash }, 'id-ash', 'Ash (no longer offered)'],
    [{ ...listed, chosen_voice: willow }, '', 'Willow, the voice she came with'],
    [listed, '', 'Willow, the voice she came with'],
  ] as [HouseholdVoice, string, string][]) {
    assert.equal(chosenValue(v), value);
    assert.deepEqual(voiceOptions(v).filter((o) => o.value === value), [{ value, label }]);
  }
});
