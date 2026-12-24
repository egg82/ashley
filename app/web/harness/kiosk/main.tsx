// The kiosk with no server behind it, for looking at its parts: `fetch` answers the device routes from the fixtures
// below and the live feed is a stub that never speaks. Query: `laid=1` answers a layout she arranged (clock, home,
// controls, conversation), else the fixed page; `cal` picks the glance's calendar (`../calendar.ts`) and lays the agenda out; `sky` its weather (`../weather.ts`), laid out too; `list` the shared list (`../list.ts`), laid out too at `listSize`; `done` what she did lately (`several`, `states`, `long`, `none`, `unread`), laid out too, `doneSize` that piece's size; `feed=<s>` a camera feed read at 2.5 s that is quiet after that many seconds (the takeover), `pic` (`now` or `recorded`) that feed as a still picture, fetched from `/api/kiosk/feed/picture/<screen>`, which whoever serves the harness answers; `click` a selector to click once it has read; `card` the seconds a card stays open (120); `talk` a conversation with cards beside her words (`TALKS`). Built by
// `node harness/kiosk/build.mjs <outdir>`, never into the app's bundle. A layout takes moves (Arrange), with `pinned`
// naming pieces pinned to start with and `refuse=1` answering every move with a refusal. It imports only what main's
// kiosk has, so the same file renders an older checkout for comparison.
import { render } from 'preact';
import { Kiosk } from '../../src/kiosk/Kiosk';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/rooms/her/chat.css';
import '../../src/kiosk/kiosk.css';
import '../../src/speech/announce.css';
import '../../src/camera/camera.css';
import { CALENDARS } from '../calendar';
import { listOf } from '../list';
import { skyOf } from '../weather';
import { kioskCard } from '../../src/camera/card';

const q = new URLSearchParams(location.search);
const at = (h: number, m = 0) => new Date(Date.UTC(2026, 10, 27, h, m)).toISOString();
const turn = (id: number, author: 'person' | 'ashley', text: string, m: number) =>
  ({ id, author, text, at: at(9, m), follows: false, continued_on: null, attachment: null, runs: [], looks: [], working: false, agree: null, voiced: false, receipts: null, agreed: null, piece_ids: [], brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [] });

const DEVICE = { id: 3, name: 'Hall tablet', place: 'hallway', card_s: Number(q.get('card') ?? 120) };
const GLANCE = {
  home: ['Maya', 'Theo'], not_connected: [], locale: 'en-GB', clock: '24h',
  calendar: [{ title: 'Dentist', day: 'today', time: '15:30', until_time: null }, { title: "Jonah's party", day: 'tomorrow', time: '14:00', until_time: null }],
};
const CONTROLS = [
  { name: 'living-lights', label: 'Living room', on: true },
  { name: 'porch-light', label: 'Porch', on: false },
  { name: 'movie-night', label: 'Movie night', on: null },
  { name: 'all-off', label: 'Everything off', on: null },
];
const CONVERSATION = { thread: 'device:3', conversation_id: 8, started_at: at(9, 50), turns: [
  turn(1, 'person', 'Is it going to rain Saturday?', 50),
  turn(2, 'ashley', "Dry until about 4. Jonah's party starts at 2, so outside is fine.", 51),
] };
// Cards beside her words: `web` among kinds only a person's screen may draw, `person` those kinds alone, `later` a line
// after the cards, `long` a page with a very long title and address at the end of a long talk.
const PERSONS = [['errand', 'open_errand:38'], ['turn', '902/22'], ['bench', '1'], ['fact', '4'], ['person', '1'], ['find', 'bracket'], ['printer', '1'], ['attention', '']].map(([kind, ref]) => ({ kind, ref }));
const WEB = { kind: 'web', ref: 'https://example.org/events/saturday-market', title: 'Saturday market: opening times and what to bring' };
const LONG_WEB = { kind: 'web', ref: `https://example.org/events/${'saturday-market-and-autumn-fair/'.repeat(8)}programme?${'q'.repeat(120)}`,
  title: `The autumn fair ${'and Saturday market, with every stall, opening time and road closure '.repeat(4)}${'Herbstjahrmarktsprogramm'.repeat(4)}` };
const cited = (id: number, m: number, brought: object[]) => ({ ...turn(id, 'ashley', 'Dry until about 4, and the market opens at 9.', m), brought_up: brought });
const ASKED = turn(3, 'person', 'Anything on Saturday morning?', 52);
const THANKS = turn(5, 'person', 'Thanks.', 54);
const EARLIER = Array.from({ length: 14 }, (_, i) => turn(10 + i, i % 2 ? 'ashley' : 'person', i % 2 ? 'Yes, both are on the list for the morning.' : 'And the bread, and the library books?', 20 + i));
const TALKS: Record<string, unknown[]> = {
  web: [ASKED, cited(4, 53, [PERSONS[0]!, WEB, ...PERSONS.slice(1)])],
  person: [ASKED, cited(4, 53, PERSONS)],
  later: [ASKED, cited(4, 53, [WEB, ...PERSONS]), THANKS],
  long: [...EARLIER, cited(40, 45, [LONG_WEB]), ASKED, cited(4, 53, [LONG_WEB])],
};

const LAYOUT = { laid_out: true, seq: 4, placed: [
  { id: 1, kind: 'clock', order: 0, size: 'small' }, { id: 2, kind: 'home', order: 1, size: 'medium' },
  { id: 3, kind: 'controls', order: 2, size: 'medium' }, { id: 4, kind: 'conversation', order: 3, size: 'full' },
] };

/** The layout as served; a move reorders it as the server would with nothing else pinned. */
const pinned = (q.get('pinned') ?? '').split(',').map(Number);
let placed = LAYOUT.placed.map((p) => ({ ...p, pinned: pinned.includes(p.id), pinned_here: pinned.includes(p.id) }));
const served = () => ({ ...LAYOUT, placed, arrange_idle_s: 60 });
function moved(body: { piece_id: number; order: number; pinned: boolean }) {
  const mover = placed.find((p) => p.id === body.piece_id)!;
  const rest = placed.filter((p) => p !== mover);
  rest.splice(body.order, 0, { ...mover, pinned: body.pinned, pinned_here: body.pinned });
  placed = rest.map((p, order) => ({ ...p, order }));
  return served();
}

const WITH_AGENDA = { ...LAYOUT, placed: [
  { id: 1, kind: 'clock', order: 0, size: 'small' }, { id: 5, kind: 'agenda', order: 1, size: 'medium' },
  { id: 2, kind: 'home', order: 2, size: 'small' }, { id: 3, kind: 'controls', order: 3, size: 'full' },
  { id: 4, kind: 'conversation', order: 4, size: 'full' },
] };

const WITH_WEATHER = { ...LAYOUT, placed: [
  { id: 1, kind: 'clock', order: 0, size: 'small' }, { id: 6, kind: 'weather', order: 1, size: 'small' },
  { id: 5, kind: 'agenda', order: 2, size: 'medium' }, { id: 3, kind: 'controls', order: 3, size: 'full' },
  { id: 4, kind: 'conversation', order: 4, size: 'full' },
] };

const done = (id: number, m: number, summary: string, undone_how: string | null = null) => ({ id, summary, at: at(8, m), undone_how });
const SEVERAL = [done(5, 55, 'Porch light off'), done(4, 40, 'Living room lamp on and Hall lamp on', 'undone'),
  done(3, 20, 'Front door locked; no change reported for Back door'), done(2, 10, 'Changed something in the house', 'waiting_on_you'), done(1, 5, 'Movie night changed')];
const DONE: Record<string, unknown[]> = {
  several: SEVERAL, none: [],
  states: [done(9, 59, 'Porch light off', 'undoing'), done(8, 50, 'Living room lamp on', 'undone'),
    done(7, 40, 'Changed something in the house', 'waiting_on_you'), done(6, 30, 'Hall lamp off', 'gone'), done(5, 20, 'Front door locked')],
  long: [done(6, 58, `${'Upstairs landing reading lamp by the…'} off, Downstairs cloakroom ceiling light…  off, Garage workbench strip light off and 9 more; no change reported for ${'Averylongunbrokennameofathing'.repeat(2)}`), ...SEVERAL, ...SEVERAL.map((r) => ({ ...r, id: r.id + 10 }))],
};
const WITH_DONE = { ...LAYOUT, placed: [
  { id: 1, kind: 'clock', order: 0, size: 'small' }, { id: 7, kind: 'board', order: 1, size: q.get('doneSize') ?? 'medium' },
  { id: 2, kind: 'home', order: 2, size: 'small' }, { id: 3, kind: 'controls', order: 3, size: 'full' },
  { id: 4, kind: 'conversation', order: 4, size: 'full' },
] };
if (q.get('done')) placed = WITH_DONE.placed.map((p) => ({ ...p, pinned: pinned.includes(p.id), pinned_here: pinned.includes(p.id) }));

const WITH_LIST = { ...LAYOUT, placed: [
  { id: 1, kind: 'clock', order: 0, size: 'small' }, { id: 8, kind: 'todo', order: 1, size: q.get('listSize') ?? 'medium' },
  { id: 2, kind: 'home', order: 2, size: 'small' }, { id: 3, kind: 'controls', order: 3, size: 'full' },
  { id: 4, kind: 'conversation', order: 4, size: 'full' },
] };
if (q.get('list')) placed = WITH_LIST.placed.map((p) => ({ ...p, pinned: pinned.includes(p.id), pinned_here: pinned.includes(p.id) }));

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

let fedAt = 0;
async function answer(path: string, init?: RequestInit): Promise<Response> {
  await new Promise((r) => setTimeout(r, 100));
  if (path.startsWith('/api/kiosk/feed')) {
    const left = Number(q.get('feed') ?? 0) - (Date.now() - fedAt) / 1000;
    const picture = q.get('pic');
    return json({ feed: left > 0 ? { camera_title: 'Front door', remaining_s: left, handback_s: 6, data_channel: null, ice_servers: [],
      picture, ...(picture && { raised_by: 'asked', raised_at: '2026-11-28T14:02:00Z' }) } : null });
  }
  if (path === '/api/kiosk/device') return json(DEVICE);
  if (path === '/api/kiosk/glance') {
    const cal = CALENDARS[q.get('cal') ?? ''];
    return json({ ...GLANCE, ...skyOf(q.get('sky')), ...listOf(q.get('list')), ...(cal && { calendar: cal.events, not_connected: cal.connected ? ['reminders'] : ['calendar', 'reminders'] }) });
  }
  if (path === '/api/kiosk/board') {
    const rows = DONE[q.get('done') ?? ''];
    return rows ? json({ lately: rows }) : json({ code: 'unavailable' }, 503);
  }
  if (path === '/api/kiosk/conversation') {
    const talk = TALKS[q.get('talk') ?? ''];
    return json(talk ? { ...CONVERSATION, turns: [...CONVERSATION.turns, ...talk] } : CONVERSATION);
  }
  if (path === '/api/kiosk/layout') return json(q.get('laid') ? (q.get('done') || q.get('list') ? served() : q.get('sky') ? WITH_WEATHER : q.get('cal') ? WITH_AGENDA : served()) : { laid_out: false, seq: 0, placed: [] });
  if (path === '/api/kiosk/layout/moves') return q.get('refuse') ? json({ code: 'refused' }, 409) : json(moved(JSON.parse(String(init?.body))));
  if (path === '/api/kiosk/controls') return json({ controls: CONTROLS });
  if (path.startsWith('/api/kiosk/controls/') && init?.method === 'POST') return json({ done: !path.endsWith('all-off') });
  if (path === '/api/spoken/limits') return json({ max_ms: 30000 });
  return json({ detail: 'not in the harness' }, 404);
}

window.fetch = (input: RequestInfo | URL, init?: RequestInit) =>
  answer(typeof input === 'string' ? input : input instanceof URL ? input.pathname : new URL(input.url).pathname, init);
class QuietSource extends EventTarget {
  onmessage = null;
  onerror = null;
  onopen = null;
  readyState = 0;
  close() {}
}
(window as unknown as { EventSource: unknown }).EventSource = QuietSource;

const click = q.get('click');
if (click) setTimeout(() => document.querySelector<HTMLElement>(click)?.click(), 900);

if (q.get('feed')) setTimeout(() => { fedAt = Date.now(); void kioskCard.read(); }, 2500);
render(<Kiosk />, document.getElementById('app')!);
