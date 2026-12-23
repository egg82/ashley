// The summary at the head of the room: how many connections need a person, and the sentence that says so.
import type { ConnectionKindInfo, HouseholdConnection } from '../../../api/types';
import { asking } from './needs.ts';

export interface Standing {
  needYou: number;
  said: string;
}

export function standingOf(connections: readonly HouseholdConnection[], kinds: readonly ConnectionKindInfo[]): Standing {
  const needYou = asking(connections, kinds).length;
  if (connections.length === 0) return { needYou, said: 'Nothing is connected yet.' };
  if (needYou === 0) return { needYou, said: 'Nothing needs you.' };
  return { needYou, said: `${needYou} ${needYou === 1 ? 'needs' : 'need'} you.` };
}
