// Where each room sits on the field. Her rooms are on a circle around her at a compass bearing; sign-in is the same
// centre seen close up, so leaving it is a pure zoom out.

export type RoomId = 'signin' | 'her' | 'workshop' | 'household' | 'devices' | 'connections' | 'spend';
export type NavRoomId = Exclude<RoomId, 'signin'>;

export interface Room {
  /** Field coordinates of the room's centre, in the field's 4000-unit space. */
  at: readonly [number, number];
  /** Camera zoom while the room is shown. */
  z: number;
}

export interface NavRoom extends Room {
  id: NavRoomId;
  path: string;
  label: string;
  /** Which part of the menu lists the room. */
  group: 'desk' | 'setup';
  /** The room's name in the menu and the crumb; a room without one is the Desk itself, which the crumb's first segment is. */
  menu?: string;
}

export const FIELD = 4000;
export const CENTRE = FIELD / 2;
const RING = 1100;

/** A point `r` from the centre at compass bearing `deg` (0 is up, clockwise). */
export function polar(deg: number, r: number): [number, number] {
  const rad = (deg * Math.PI) / 180;
  return [CENTRE + r * Math.sin(rad), CENTRE - r * Math.cos(rad)];
}

function nav(id: NavRoomId, path: string, deg: number, label: string, group: NavRoom['group'], menu?: string): NavRoom {
  const at: [number, number] = deg === 0 ? [CENTRE, CENTRE] : polar(deg, RING);
  return { id, path, at, z: 1, label, group, ...(menu ? { menu } : {}) };
}

export const NAV: readonly NavRoom[] = [
  nav('her', '/', 0, 'Ashley', 'desk'),
  nav('workshop', '/workshop', 180, 'Workshop', 'desk', 'Benches'),
  nav('household', '/household', 20, 'Household', 'setup', 'Household'),
  nav('devices', '/devices', 70, 'Devices', 'setup', 'Devices & kiosks'),
  nav('spend', '/usage', 125, 'Usage', 'setup', 'Usage'),
  nav('connections', '/connections', 250, 'Connections', 'setup', 'Connections'),
];

export const SIGNIN: Room = { at: [CENTRE, CENTRE], z: 2.4 };

export function room(id: RoomId): Room {
  return id === 'signin' ? SIGNIN : NAV.find((r) => r.id === id)!;
}

/** The room a path names, its own or one under it (`/workshop/12`); any path no room claims opens her room. */
export function roomForPath(path: string): NavRoom {
  return roomIn(NAV, path);
}

function roomIn(rows: readonly NavRoom[], path: string): NavRoom {
  return rows.find((r) => r.path === path || (r.path !== '/' && path.startsWith(`${r.path}/`))) ?? rows[0]!;
}

/** The bench a path names (`/workshop/<id>`), or null. */
export function benchOf(path: string): number | null {
  const m = /^\/workshop\/(\d+)\/?$/.exec(path);
  return m ? Number(m[1]) : null;
}

/** The model catalogue page, which the connections room holds for an admin. */
export const CATALOGUE_PATH = '/connections/catalogue';

export function isCataloguePath(path: string): boolean {
  return path === CATALOGUE_PATH || path === `${CATALOGUE_PATH}/`;
}

/** The path of room `id`, or of bench `bench` in the workshop. */
export function pathTo(id: NavRoomId, bench: number | null): string {
  return bench === null ? NAV.find((r) => r.id === id)!.path : `/workshop/${bench}`;
}

/** Whether `path` is one of the rooms' own routes: a room, or a bench. */
export function isRoomPath(path: string): boolean {
  return NAV.some((r) => r.path === path) || benchOf(path) !== null;
}

export interface MenuEntry {
  label: string;
  path: string;
  group: NavRoom['group'];
  /** Left out of a member's menu: the page is unreadable to them. */
  admin?: true;
}

const CATALOGUE_ENTRY: MenuEntry = { label: 'Model catalogue', path: CATALOGUE_PATH, group: 'setup', admin: true };

/** Every room the menu lists, Desk rooms then Set up rooms. A member's menu leaves out only what they cannot read. */
export function menuFor(admin: boolean, rows: readonly NavRoom[] = NAV): MenuEntry[] {
  const entries = rows.flatMap((r): MenuEntry[] => (r.menu ? [{ label: r.menu, path: r.path, group: r.group }] : []));
  return [...entries, CATALOGUE_ENTRY].filter((e) => admin || !e.admin);
}

export interface YouEntry {
  label: string;
  /** The room the panel lives in, and the id of its heading there. */
  path: string;
  anchor: string;
}

/** The person's own settings, each a panel in the room that holds it today. */
export const YOU: readonly YouEntry[] = [
  { label: 'Quiet hours', path: '/household', anchor: 'hh-quiet-h' },
  { label: 'What she may just do', path: '/household', anchor: 'hh-trust-h' },
  { label: 'Notifications on this device', path: '/devices', anchor: 'dv-push-h' },
  { label: 'Linked accounts', path: '/devices', anchor: 'dv-linked-h' },
];

export interface Crumb {
  label: string;
  /** Where the segment links; null for the page itself and for Set up, which is no page. */
  href: string | null;
}

/** Where `path` sits, Desk first: `Desk`, `Desk › Benches › <bench title>`, `Desk › Set up › <room>`. `titles` holds the open benches' titles by id. */
export function crumbFor(path: string, titles: ReadonlyMap<number, string>, rows: readonly NavRoom[] = NAV): Crumb[] {
  const desk: Crumb = { label: 'Desk', href: '/' };
  const bench = benchOf(path);
  if (bench !== null) {
    const workshop = roomIn(rows, '/workshop');
    return [desk, { label: workshop.menu!, href: workshop.path }, { label: titles.get(bench) ?? 'Bench', href: null }];
  }
  const r = roomIn(rows, path);
  if (!r.menu) return [{ ...desk, href: null }];
  const here: Crumb = { label: r.menu, href: null };
  if (r.group === 'desk') return [desk, here];
  const setup: Crumb = { label: 'Set up', href: null };
  if (!isCataloguePath(path)) return [desk, setup, here];
  return [desk, setup, { label: r.menu, href: r.path }, { label: CATALOGUE_ENTRY.label, href: null }];
}
