// The devices as data: which room each is drawn in and as what. Pure, so the layout is tested without a page.
import type { ListedDevice } from '../../api/types';

export type Room = { key: string; name: string; devices: ListedDevice[] };
export type Glyph = 'satellite' | 'screen' | 'discord' | 'house';

/** The group for what is wired to no room: the house itself and a Discord server. */
export const NO_ROOM = 'not in a room';

/** Where a device is drawn comes from what it is wired to (`form`) and, for the rest, its `place`; never from its name. Rooms
 *  read alphabetically, the no-room group last. */
export function roomsOf(devices: ListedDevice[]): Room[] {
  const rooms = new Map<string, Room>();
  for (const d of devices) {
    const wired = d.form === 'house' || d.form === 'discord_server';
    const name = wired ? 'Not in a room' : d.place.trim();
    const key = wired ? NO_ROOM : name.toLowerCase();
    const room = rooms.get(key) ?? { key, name, devices: [] };
    room.devices.push(d);
    rooms.set(key, room);
  }
  const last = (r: Room) => (r.key === NO_ROOM ? 1 : 0);
  return [...rooms.values()].sort((a, b) => last(a) - last(b) || a.key.localeCompare(b.key));
}

/** What a device is drawn as: what it is wired to, else whether it hears (a satellite) or shows text (a screen). */
export function glyphOf(d: ListedDevice): Glyph {
  if (d.form === 'house') return 'house';
  if (d.form === 'discord_server') return 'discord';
  return d.form === 'satellite' || d.medium === 'spoken' ? 'satellite' : 'screen';
}

/** The device shown first: one that takes controls, else the first drawn. */
export function firstSelected(devices: ListedDevice[]): number | null {
  return (devices.find((d) => d.takes_controls) ?? devices[0])?.id ?? null;
}
