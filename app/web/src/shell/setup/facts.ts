// What the Set up frame reads: each area's figures, each read on its own so one that fails shows as unknown while the
// others still show, and the board's rows (the Waiting on you lane), which only an admin sees.
import { computed, signal } from '@preact/signals';
import { getConnections } from '../../api/connections';
import { getDevices } from '../../api/client';
import { getPeople } from '../../api/people';
import { connectionsState, held, kinds } from '../../rooms/connections/connections';
import { person } from '../../session/session';
import { work, workState } from '../../session/work';
import type { SetupFacts } from './needs';

const counts = signal({ devices: null as number | null, people: null as number | null, connections: null as SetupFacts['connections'] });

export const facts = computed<SetupFacts>(() => ({
  ...counts.value,
  // What the Connections room holds is newer than the frame's own read.
  connections: connectionsState.value === 'ready' ? { held: held.value, offered: kinds.value } : counts.value.connections,
  waiting: !person.value?.admin ? [] : workState.value === 'ready' ? work.value : null,
}));

async function count<T, R>(read: () => Promise<T>, of: (got: T) => R): Promise<R | null> {
  try {
    return of(await read());
  } catch {
    return null;
  }
}

export async function loadFacts(): Promise<void> {
  const [devices, people, connections] = await Promise.all([
    count(getDevices, (d) => d.devices.length),
    count(getPeople, (p) => p.people.length),
    count(getConnections, (c) => ({ held: c.connections, offered: c.offered })),
  ]);
  counts.value = { devices, people, connections };
}
