// Her, under Settings: the voice the household hears her in, what she always knows about the household, her manner in it and how she says its words.
import { household, householdState } from '../../household/household';
import { HerMark } from '../../shell/her/HerMark';
import { Down } from './HouseholdRoom';
import { Lexicon } from './Lexicon';
import { Manner } from './Manner';
import { Notebook } from './Notebook';
import { SaveBar } from './SaveBar';
import { useHouseholdRoom } from './useHouseholdRoom';
import { VoicePanel } from './VoicePanel';

export function MannerRoom() {
  useHouseholdRoom();
  const down = householdState.value === 'unavailable' && !household.value;
  return (
    <div class="set hh">
      <div class="set-head">
        <h1>Her</h1>
        <span class="set-dock"><HerMark size={30} /></span>
      </div>
      {down ? <Down /> : (
        <div class="hh-grid">
          <div class="hh-col">
            <div class="hh-o3"><VoicePanel /></div>
            <div class="hh-o4"><Notebook /></div>
            <div class="hh-o5"><Manner /></div>
          </div>
          <div class="hh-col">
            <div class="hh-o6"><Lexicon /></div>
          </div>
        </div>
      )}
      <SaveBar />
    </div>
  );
}
