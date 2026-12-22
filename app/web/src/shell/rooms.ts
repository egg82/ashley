// The pages the shell opens, by path: each a row of `NAV`. A path no row claims opens her room (the Desk).

export type RoomId = 'signin' | 'her' | 'find' | 'board' | 'house' | 'you' | 'workshop' | 'project' | 'chat' | 'household' | 'manner' | 'devices' | 'connections' | 'spend' | 'needs';
export type NavRoomId = Exclude<RoomId, 'signin'>;

export interface NavRoom {
  id: NavRoomId;
  path: string;
  /** The page's name in the sidebar and the crumb. */
  label: string;
  /** Under Settings, or a page of its own. */
  group: 'page' | 'settings';
}

export const NAV: readonly NavRoom[] = [
  { id: 'her', path: '/', label: 'Home', group: 'page' },
  { id: 'find', path: '/find', label: 'Find', group: 'page' },
  { id: 'board', path: '/board', label: 'Her board', group: 'page' },
  { id: 'house', path: '/house', label: 'The house', group: 'page' },
  { id: 'you', path: '/you', label: 'You', group: 'page' },
  { id: 'workshop', path: '/workshop', label: 'Projects', group: 'page' },
  { id: 'project', path: '/project', label: 'Projects', group: 'page' },
  { id: 'chat', path: '/chat', label: 'Chats', group: 'page' },
  { id: 'household', path: '/settings/household', label: 'Household', group: 'settings' },
  { id: 'manner', path: '/settings/her', label: 'Her', group: 'settings' },
  { id: 'devices', path: '/settings/devices', label: 'Devices & kiosks', group: 'settings' },
  { id: 'spend', path: '/settings/usage', label: 'Usage', group: 'settings' },
  { id: 'connections', path: '/settings/connections', label: 'Connections', group: 'settings' },
  { id: 'needs', path: '/settings/needs', label: 'Needs you', group: 'settings' },
];

/** The paths of an earlier shell, which the backend and her own words still link: each now lives under Settings. */
export const MOVED: Readonly<Record<string, string>> = {
  '/household': '/settings/household',
  '/devices': '/settings/devices',
  '/usage': '/settings/usage',
  '/connections': '/settings/connections',
  '/connections/catalogue': '/settings/connections/catalogue',
  '/settings': '/settings/household',
};

/** The room a path names, its own or one under it (`/project/12`); any path no room claims opens her room. */
export function roomForPath(path: string): NavRoom {
  return roomIn(NAV, path);
}

function roomIn(rows: readonly NavRoom[], path: string): NavRoom {
  return rows.find((r) => r.path === path || (r.path !== '/' && path.startsWith(`${r.path}/`))) ?? rows[0]!;
}

/** The project a path names (`/project/<id>`), or null. */
export function projectOf(path: string): number | null {
  const m = /^\/project\/(\d+)\/?$/.exec(path);
  return m ? Number(m[1]) : null;
}

/** Whether a path is the list of all chats (`/chat`). */
export function isChatList(path: string): boolean {
  return /^\/chat\/?$/.test(path);
}

/** The chat a path names (`/chat/<id>`), or null. */
export function chatOf(path: string): number | null {
  const m = /^\/chat\/(\d+)\/?$/.exec(path);
  return m ? Number(m[1]) : null;
}

/** The chat whose bench view a path names (`/chat/<id>/bench`), or null. */
export function chatBenchOf(path: string): number | null {
  const m = /^\/chat\/(\d+)\/bench\/?$/.exec(path);
  return m ? Number(m[1]) : null;
}

/** Where `path` lives now, when it is an earlier one: a row of `MOVED`, or a bench's old page (`/workshop/<id>`), which is
 * its project's. Null for a path that has not moved. */
export function movedTo(path: string): string | null {
  const at = path.length > 1 ? path.replace(/\/+$/, '') : path;
  const bench = /^\/workshop\/(\d+)$/.exec(at);
  return bench ? `/project/${bench[1]}` : MOVED[at] ?? null;
}

/** The model catalogue page, which the connections room holds for an admin. */
export const CATALOGUE_PATH = '/settings/connections/catalogue';

export function isCataloguePath(path: string): boolean {
  return path === CATALOGUE_PATH || path === `${CATALOGUE_PATH}/`;
}

/** The path of room `id`, or of the project holding bench `bench`. */
export function pathTo(id: NavRoomId, bench: number | null): string {
  return bench === null ? NAV.find((r) => r.id === id)!.path : `/project/${bench}`;
}

/** Whether `path` is one of the shell's own routes: a page, a project, a chat, or an earlier path that now redirects. */
export function isRoomPath(path: string): boolean {
  return NAV.some((r) => r.path === path) || projectOf(path) !== null || chatOf(path) !== null || chatBenchOf(path) !== null || movedTo(path) !== null;
}

export interface YouEntry {
  label: string;
  /** The room the panel lives in, and the id of its heading there. */
  path: string;
  anchor: string;
}

/** The person's own settings, each a panel in the room that holds it today. */
export const YOU: readonly YouEntry[] = [
  { label: 'Quiet hours', path: '/settings/household', anchor: 'hh-quiet-h' },
  { label: 'What she may just do', path: '/settings/household', anchor: 'hh-trust-h' },
  { label: 'Notifications on this device', path: '/settings/devices', anchor: 'dv-push-h' },
  { label: 'Linked accounts', path: '/settings/devices', anchor: 'dv-linked-h' },
];

export interface Crumb {
  label: string;
  /** Where the segment links; null for the page itself. */
  href: string | null;
}

/** Where `path` sits: the page's name, `Projects › <bench title>`, `Chats › <chat title>` (`<project title> › <chat title>` for a chat in a project), `Settings › <area>`, `Settings › Connections › Model catalogue`. `titles` holds the open benches' titles by id. */
export function crumbFor(path: string, titles: ReadonlyMap<number, string>, rows: readonly NavRoom[] = NAV, chat?: string, project?: { id: number; title: string }): Crumb[] {
  const bench = projectOf(path);
  if (chatOf(path) !== null) {
    const head = project ? { label: project.title, href: `/project/${project.id}` } : { label: 'Chats', href: '/chat' };
    return [head, { label: chat ?? 'Chat', href: null }];
  }
  const r = roomIn(rows, path);
  if (bench !== null) return [{ label: r.label, href: '/workshop' }, { label: titles.get(bench) ?? 'Project', href: null }];
  if (r.group === 'page') return [{ label: r.label, href: null }];
  const settings: Crumb = { label: 'Settings', href: MOVED['/settings']! };
  if (!isCataloguePath(path)) return [settings, { label: r.label, href: null }];
  return [settings, { label: r.label, href: r.path }, { label: 'Model catalogue', href: null }];
}
