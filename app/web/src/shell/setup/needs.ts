// What the Set up frame says about each area and what needs a person, as pure functions over facts read elsewhere.
// A fact that could not be read is null and shows as unknown, never as nothing waiting.

export type AreaId = 'devices' | 'people' | 'connections';

export interface Signin {
  id: string;
  username: string;
  lastTried: string;
}

export interface SetupFacts {
  devices: number | null;
  people: number | null;
  connections: number | null;
  /** The sign-ins waiting to be let in; null when unread, which is every member's case (only an admin may read them). */
  signins: Signin[] | null;
}

export interface Status {
  text: string;
  tone: 'quiet' | 'warn' | 'unknown';
}

const UNREAD: Status = { text: 'not read', tone: 'unknown' };

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

export function areaStatus(area: AreaId, f: SetupFacts): Status {
  switch (area) {
    case 'devices':
      return f.devices === null ? UNREAD : { text: count(f.devices, 'device', 'devices'), tone: 'quiet' };
    case 'people':
      if (f.signins?.length) return { text: `${count(f.signins.length, 'sign-in', 'sign-ins')} waiting`, tone: 'warn' };
      return f.people === null ? UNREAD : { text: count(f.people, 'person', 'people'), tone: 'quiet' };
    case 'connections':
      if (f.connections === null) return UNREAD;
      return { text: f.connections ? `${f.connections} connected` : 'none connected', tone: 'quiet' };
  }
}

export interface Need {
  key: string;
  kind: 'signin';
  title: string;
  sub: string;
  act: string;
  /** The room that holds the action. */
  path: string;
}

/** The Set up rows of what waits on a person; null when they could not be read. */
export function needsYou(f: SetupFacts): Need[] | null {
  if (f.signins === null) return null;
  return f.signins.map((s) => ({
    key: `signin:${s.id}`, kind: 'signin', title: `${s.username} is waiting to be let in`, sub: 'sign-in provider', act: 'Let in', path: '/household',
  }));
}

const KIND_PHRASE: Record<Need['kind'], readonly [one: string, many: string]> = {
  signin: ['a sign-in to let in', 'sign-ins to let in'],
};
const NUMBER = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];

/** Her one line over the rows: how many things, then the kinds. Null when the rows are unread. */
export function herLine(rows: readonly Need[] | null): string | null {
  if (rows === null) return null;
  if (!rows.length) return 'Nothing here needs you.';
  const kinds = [...new Set(rows.map((r) => r.kind))];
  const phrases = kinds.map((k) => KIND_PHRASE[k][rows.filter((r) => r.kind === k).length === 1 ? 0 : 1]);
  const n = rows.length;
  return `${NUMBER[n] ?? String(n)} ${n === 1 ? 'thing needs' : 'things need'} you: ${phrases.join(', ')}.`;
}
