// What the household's rooms (Household and Her, both of the household's settings) do on opening and leaving: read what they
// show, land on a linked panel (`/settings/household#hh-quiet-h`) once drawn, and let go of what they said and of her.
import { useEffect } from 'preact/hooks';
import { householdSaid, loadHousehold } from '../../household/household';
import { herRoomLeft } from '../../shell/her/state';
import { loadLexicon } from './lexiconWords';

export function useHouseholdRoom(): void {
  useEffect(() => {
    void loadLexicon();
    void loadHousehold();
    requestAnimationFrame(() => document.getElementById(location.hash.slice(1))?.scrollIntoView());
    return () => {
      householdSaid.value = null;
      herRoomLeft();
    };
  }, []);
}
