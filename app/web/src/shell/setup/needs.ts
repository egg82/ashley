// What the Set up frame says about each area and what needs a person, as pure functions over facts read elsewhere.
// A fact that could not be read is null and shows as unknown, never as nothing waiting.
import type { WorkItem } from '../../api/types';

export type AreaId = 'devices' | 'people' | 'connections' | 'her' | 'usage' | 'needs';

export interface SetupFacts {
  devices: number | null;
  people: number | null;
  connections: number | null;
  /** The board's work items; null when unread, which is every member's case (only an admin sees Set up's rows). */
  waiting: WorkItem[] | null;
}

export interface Status {
  text: string;
  tone: 'quiet' | 'warn' | 'unknown';
}

const UNREAD: Status = { text: 'not read', tone: 'unknown' };

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

function ofKind(f: SetupFacts, kind: SetupKind): number {
  return (f.waiting ?? []).filter((i) => i.kind === kind && i.lane === 'waiting').length;
}

export function areaStatus(area: AreaId, f: SetupFacts): Status {
  switch (area) {
    case 'devices': {
      if (f.devices === null) return UNREAD;
      const bare = ofKind(f, 'satellite_host');
      const text = count(f.devices, 'device', 'devices');
      return bare ? { text: `${text} · ${bare} ${bare === 1 ? 'needs' : 'need'} a host`, tone: 'warn' } : { text, tone: 'quiet' };
    }
    case 'people': {
      const waiting = ofKind(f, 'signin_waiting');
      if (waiting) return { text: `${count(waiting, 'sign-in', 'sign-ins')} waiting`, tone: 'warn' };
      return f.people === null ? UNREAD : { text: count(f.people, 'person', 'people'), tone: 'quiet' };
    }
    case 'connections':
      if (f.connections === null) return UNREAD;
      return { text: f.connections ? `${f.connections} connected` : 'none connected', tone: 'quiet' };
    case 'her':
      return { text: 'What she knows, her manner, say it right', tone: 'quiet' };
    case 'usage':
      return { text: 'Calls and spend', tone: 'quiet' };
    case 'needs': {
      const rows = needsYou(f);
      if (rows === null) return UNREAD;
      return rows.length ? { text: `${rows.length} waiting`, tone: 'warn' } : { text: 'Nothing waiting', tone: 'quiet' };
    }
  }
}

/** The work kinds Set up raises, each with where its action goes. */
export const SETUP_KINDS = {
  signin_waiting: { sub: 'sign-in provider', act: 'Let in', path: '/settings/household', phrase: ['a sign-in to let in', 'sign-ins to let in'] },
  satellite_host: { sub: 'voice satellite', act: 'Set host', path: '/settings/devices', phrase: ['a satellite to give a host', 'satellites to give a host'] },
} as const;
export type SetupKind = keyof typeof SETUP_KINDS;

export function setupKind(kind: string): SetupKind | null {
  return Object.hasOwn(SETUP_KINDS, kind) ? (kind as SetupKind) : null;
}

export interface Need {
  key: string;
  kind: SetupKind;
  title: string;
  sub: string;
  act: string;
  /** The room that holds the action. */
  path: string;
}

/** The Set up rows of the Waiting on you lane; null when the board could not be read. */
export function needsYou(f: SetupFacts): Need[] | null {
  if (f.waiting === null) return null;
  const rows: Need[] = [];
  for (const i of f.waiting) {
    const kind = setupKind(i.kind);
    if (kind && i.lane === 'waiting') rows.push({ key: `${kind}:${i.target_id ?? i.id}`, kind, title: i.title, sub: SETUP_KINDS[kind].sub, act: SETUP_KINDS[kind].act, path: SETUP_KINDS[kind].path });
  }
  return rows;
}

const NUMBER = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];

/** Her one line over the rows: how many things, then the kinds. Null when the rows are unread. */
export function herLine(rows: readonly Need[] | null): string | null {
  if (rows === null) return null;
  if (!rows.length) return 'Nothing here needs you.';
  const kinds = [...new Set(rows.map((r) => r.kind))];
  const phrases = kinds.map((k) => SETUP_KINDS[k].phrase[rows.filter((r) => r.kind === k).length === 1 ? 0 : 1]);
  const n = rows.length;
  return `${NUMBER[n] ?? String(n)} ${n === 1 ? 'thing needs' : 'things need'} you: ${phrases.join(', ')}.`;
}
