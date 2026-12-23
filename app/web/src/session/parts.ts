// The parts' sources on a signed-in person's screens: the house column and the cards brought up beside her words read
// the same ones.
import { getBench } from '../api/benches';
import type { PartSources } from '../components/parts/registry';
import { send } from '../rooms/her/chat';
import { errandSource } from './errands';
import { findSource } from './find';
import { houseAgenda, houseAttention, houseControls, houseHome, houseWeather } from './house';
import { householdFacts } from './facts';
import { personSource } from './person';
import { housePrinters } from './printers';

const find = findSource((words) => void send(words));

export const PERSON_SOURCES: PartSources = {
  signedIn: true,
  controls: houseControls, home: houseHome, attention: houseAttention, printer: housePrinters, agenda: houseAgenda, weather: houseWeather, person: personSource, fact: householdFacts,
  find,
  cited: { conversation: find.conversation, openBench: find.openBench, bench: getBench },
  errand: { ...errandSource, ask: (words) => void send(words) },
  conversation: () => null,
};
