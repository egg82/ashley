// Household, under Settings: the household's own settings read back as a sentence, where and when the house is, the
// signed-in person's own quiet hours and what she may just do, and its people. What she knows and how she speaks are Her.
import { household, householdState, loadHousehold } from '../../household/household';
import { HerMark } from '../../shell/her/HerMark';
import { PeoplePanel } from './PeoplePanel';
import { QuietPanel } from './QuietPanel';
import { SayLine } from './SayLine';
import { SaveBar } from './SaveBar';
import { Sentence } from './Sentence';
import { TrustPanel } from './TrustPanel';
import { useHouseholdRoom } from './useHouseholdRoom';
import { Where } from './Where';

export function Down() {
  const unavailable = householdState.value === 'unavailable';
  return (
    <div class="panel set-down hh-down" role="alert">
      <div class="set-down-says">
        <b>{unavailable ? "Can't reach her right now." : "The household didn't load."}</b>
        <button class="btn" type="button" onClick={() => void loadHousehold()}>Try again</button>
      </div>
    </div>
  );
}

function Reading() {
  const failed = householdState.value === 'failed' || householdState.value === 'unavailable';
  if (household.value) return <Sentence />;
  return failed ? <Down /> : <span class="meta">Reading the household…</span>;
}

function Cards() {
  return (
    <div class="hh-grid">
      <div class="hh-col">
        <div class="hh-o1"><Reading /></div>
        <div class="hh-o8"><QuietPanel /></div>
        <div class="hh-o9"><TrustPanel /></div>
      </div>
      <div class="hh-col">
        <div class="hh-o2"><Where /></div>
        <div class="hh-o3"><SayLine /></div>
        <div class="hh-o7"><PeoplePanel /></div>
      </div>
    </div>
  );
}

export function HouseholdRoom() {
  useHouseholdRoom();
  return (
    <div class="set hh">
      <div class="set-head">
        <h1>Household</h1>
        <span class="set-dock"><HerMark size={30} /></span>
      </div>
      {householdState.value === 'unavailable' && !household.value ? <Down /> : <Cards />}
      <SaveBar />
    </div>
  );
}
