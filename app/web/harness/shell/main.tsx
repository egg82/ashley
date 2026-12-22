// The whole shell, frame and routes, with no server behind it: `fetch` answers the routes the pages read from the Desk
// harness's fixtures, so any path (`/`, `/board`, `/house`, `/you`, `/settings/household`, `/workshop`) can be opened and
// looked at. Query: `att` needs (default), zero or unknown for the house glance; `away=1` has her working at a bench the
// page is not on (the presence pill and the Follow and Stay bar). Paths no route answers are logged to `window.unanswered`.
// Built by `node harness/shell/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import { LocationProvider } from 'preact-iso';
import { benchChangedBy } from '../../src/shell/her/moves';
import { Shell } from '../../src/shell/Shell';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/shell/frame/frame.css';
import '../../src/shell/pages/pages.css';
import '../../src/shell/setup/setup.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/her/chat.css';
import '../../src/kiosk/kiosk.css';
import '../../src/rooms/her/desk.css';
import '../../src/rooms/her/home/home.css';
import '../../src/rooms/her/board/boardPage.css';
import '../../src/rooms/workshop/workshop.css';
import '../../src/rooms/memory/memory.css';
import '../../src/rooms/household/household.css';
import '../../src/rooms/household/household-side.css';
import '../../src/components/parts/person.css';
import '../../src/components/parts/errand.css';
import type { WorkItem } from '../../src/api/types';
import { FACTS, PRINTS } from '../person/fixtures';
import { ASKING, CONTROLS, CONVERSATION, glanceOf, PRINTERS, WORK } from '../desk/fixtures';

const q = new URLSearchParams(location.search);
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const me = { id: 1, name: 'Sam Reed', household_id: 1, admin: true };
const at = '2026-11-27T10:00:00Z';
const BENCHES = ['Living room shelf', 'Garden irrigation', 'Kitchen refresh'].map((title, i) => (
  { id: i + 1, title, opened_at: at, closed_at: null, work: [], piece_count: 3, last_changed_at: at, thread: `bench-${i + 1}` }));
const HOUSEHOLD = {
  id: 1, name: 'Reed household', timezone: 'Europe/London', profile: 'Sam and Jo live here with Kit and the cat.', profile_limit: 2000, locale: 'en-GB',
  unit_system: 'metric', clock: '24h', latitude: 51.5, longitude: -0.12,
};
const PEOPLE = { admins_from: 'ashley', people: [me, { id: 2, household_id: 1, name: 'Jo', admin: false }, { id: 3, household_id: 1, name: 'Kit', admin: false }] };

const day = (h: number, m: number) => `2026-11-27T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00Z`;
const flags = { can_tap: false, can_undo: false };
const MORE: WorkItem[] = [
  { kind: 'reminder', id: 61, title: 'Give Miso his medicine', state: 'running', lane: 'doing', at: day(18, 0), repeats: true, method: null, ...flags },
  { kind: 'standing_errand', id: 62, title: 'Put the bins out', state: 'running', lane: 'doing', at: day(19, 0), repeats: true, method: 'check_calendar', ...flags },
  { kind: 'reminder', id: 63, title: 'Parcel arrived', state: 'waiting_on_you', lane: 'waiting', at: day(15, 0), repeats: false, ...flags },
  { kind: 'signin_waiting', id: 64, title: 'Jo is asking to sign in', state: 'waiting_on_you', lane: 'waiting', at: day(9, 0), repeats: false, ...flags },
];
const TRUST = {
  connection_id: null, revision: 3, updated_at: null,
  rows: [
    { kind: 'reminder_set', label: 'Set a reminder you asked for', value: 'act', locked: null, can_loosen: true, shipped: 'act' },
    { kind: 'house_light', label: 'Change a light or scene', value: 'act', locked: null, can_loosen: true, shipped: 'act' },
    { kind: 'house_delete', label: 'Delete an automation', value: 'offer', locked: 'irreversible', can_loosen: false, shipped: 'offer' },
    { kind: 'print_queue', label: 'Queue a print', value: 'offer', locked: null, can_loosen: true, shipped: 'offer' },
  ],
};

(window as unknown as { unanswered: string[] }).unanswered = [];

function answer(path: string): Response {
  if (path === '/api/me') return json({ person: me });
  if (path === '/api/health') return json({ status: 'ok', version: 'harness' });
  if (path === '/api/benches') return json({ benches: BENCHES });
  if (path === '/api/benches/closed') return json({ benches: [] });
  if (path === '/api/workshop/kinds') return json({ kinds: [], limits: {} });
  if (path === '/api/chat/conversation') return json({ ...CONVERSATION, turns: [...CONVERSATION.turns, ASKING].slice(0, 3) });
  if (path.startsWith('/api/chat/conversations')) return json({ conversations: [], next: null });
  if (path === '/api/work') return json({ entries: [...WORK, ...MORE] });
  if (path === '/api/memory/facts') return json({ items: FACTS });
  if (path === '/api/memory/voice') return json({ prints: PRINTS });
  if (path === '/api/house/glance') return json(glanceOf(q.get('att') ?? 'needs'));
  if (path === '/api/house/controls') return json({ controls: CONTROLS });
  if (path === '/api/house/printers') return json({ printers: PRINTERS });
  if (path === '/api/household') return json(HOUSEHOLD);
  if (path === '/api/household/quiet') return json({ quiet: { start: 22, end: 7, timezone: 'Europe/London' } });
  if (path === '/api/people') return json(PEOPLE);
  if (path === '/api/trust') return json(TRUST);
  (window as unknown as { unanswered: string[] }).unanswered.push(path);
  return json({ detail: 'not in the harness' }, 404);
}

class QuietFeed extends EventTarget {
  onmessage = null;
  onerror = null;
  close(): void {}
}
(window as unknown as { EventSource: unknown }).EventSource = QuietFeed;

window.fetch = async (input: RequestInfo | URL) => {
  await new Promise((r) => setTimeout(r, 100));
  return answer(typeof input === 'string' ? input : input instanceof URL ? input.pathname : new URL(input.url).pathname);
};

if (q.get('away') === '1') setTimeout(() => benchChangedBy(2, 'her'), 1500);

render(
  <LocationProvider scope={/^\/(?!api\/)/}>
    <Shell />
  </LocationProvider>,
  document.getElementById('app')!,
);
