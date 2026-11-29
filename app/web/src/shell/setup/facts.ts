// What the Set up frame's left and right columns read: a count per area, each read on its own so one that fails shows as
// unknown while the others still show, and the board's rows (the Waiting on you lane), which only an admin sees.
import { computed, signal } from '@preact/signals';
import { getConnections } from '../../api/connections';
import { getDevices } from '../../api/client';
import { getPeople } from '../../api/people';
import { person } from '../../session/session';
import { work, workState } from '../../session/work';
import type { SetupFacts } from './needs';

const counts = signal({ devices: null as number | null, people: null as number | null, connections: null as number | null });

export const facts = computed<SetupFacts>(() => ({
  ...counts.value,
  waiting: person.value?.admin && workState.value === 'ready' ? work.value : null,
}));

async function count<T>(read: () => Promise<T>, of: (got: T) => number): Promise<number | null> {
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
    count(getConnections, (c) => c.connections.length),
  ]);
  counts.value = { devices, people, connections };
}
