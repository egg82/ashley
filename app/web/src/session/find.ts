// The Find part's source on a signed-in person's screens: the records route, the person's own conversations, and the
// bench's own route and focus ask for following a workshop record. Where her words go is the shell's (`ask`).
import { getBenches, getClosedBenches, getPast } from '../api/client';
import { getFind } from '../api/find';
import type { FindSource } from '../components/parts/sources';
import { benches, reopen } from '../rooms/workshop/model/benches';
import { focusAsk } from '../rooms/workshop/canvas/state';
import { go } from '../shell/her/moves';
import { pathTo } from '../shell/rooms';
import { person } from './session';

export function findSource(ask: (words: string) => void): FindSource {
  return {
    find: getFind,
    openBench(bench, piece) {
      if (piece !== null) focusAsk.value = piece;
      go(pathTo('workshop', bench));
    },
    async benches() {
      const [open, closed] = await Promise.all([getBenches(), getClosedBenches()]);
      benches.value = open.benches;
      return { open: open.benches, closed: closed.benches };
    },
    reopen: async (bench) => (await reopen(bench)) !== null,
    conversation: getPast,
    me: () => String(person.value?.id ?? ''),
    ask,
  };
}
