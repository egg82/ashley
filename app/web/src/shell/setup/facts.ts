// What the Set up frame's left and right columns read: a count per area and the sign-ins waiting, each read on its own
// so one that fails shows as unknown while the others still show.
import { signal } from '@preact/signals';
import { getConnections } from '../../api/connections';
import { getDevices } from '../../api/client';
import { getPeople, getWaiting } from '../../api/people';
import { person } from '../../session/session';
import type { SetupFacts } from './needs';

export const facts = signal<SetupFacts>({ devices: null, people: null, connections: null, signins: null });

async function count<T>(read: () => Promise<T>, of: (got: T) => number): Promise<number | null> {
  try {
    return of(await read());
  } catch {
    return null;
  }
}

export async function loadFacts(): Promise<void> {
  const admin = Boolean(person.value?.admin);
  const [devices, people, connections, signins] = await Promise.all([
    count(getDevices, (d) => d.devices.length),
    count(getPeople, (p) => p.people.length),
    count(getConnections, (c) => c.connections.length),
    admin ? getWaiting(false).catch(() => null) : null,
  ]);
  facts.value = {
    devices, people, connections,
    signins: signins?.map((s) => ({ id: s.signin_id, username: s.username, lastTried: s.last_tried_at })) ?? null,
  };
}
