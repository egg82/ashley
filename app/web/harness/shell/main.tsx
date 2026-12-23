// The whole shell, frame and routes, with no server behind it: `fetch` answers the routes the pages read from the Desk
// harness's fixtures, so any path (`/`, `/board`, `/house`, `/you`, `/settings/household`, `/workshop`) can be opened and
// looked at. Query: `att` needs (default), zero or unknown for the house glance; `cal` picks the glance's calendar (`../calendar.ts`); `sky` its weather (`../weather.ts`); `away=1` has her working at a bench the
// page is not on (the presence pill and the Follow and Stay bar). `/chat/5` is a chat with a document, a 3D model and a code piece
// under its turns, three saves in the panel, one with a newer version (`long=1` gives it a long title); `?offered=none` empties the board's Would like to lane; `/chat/6` is one with nothing yet; `/chat?all=…` lists them
// all (`everyChat`). Chat 5 has a checklist: `?sim=…` simulates the model pieces (`sims.ts`), `?lines=3` or `?lines=12-18` highlights lines of its code piece, `?list=open|done|long` sets what is ticked, `?tickfail=1` refuses a tick and `?shut=1` closes its bench; `?turns=…` gives the Home Assistant connection settings (`connectionSettings.ts`); `/project/1` has a save of its own. Paths no route answers are logged to `window.unanswered`. `/?signin=failed|unmapped|removed` is the sign-in page of a sign-in that came back refused.
// `?calm=1` leaves nothing waiting on a person in the settings pages.
// `?capture=<file name>` puts a capture of that file in chat 5, read by the app's own code where `captures.py` serves the page.
// Built by `node harness/shell/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import { LocationProvider } from 'preact-iso';
import { CALENDARS } from '../calendar';
import { skyOf } from '../weather';
import { screenCard } from '../../src/camera/card';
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
import '../../src/camera/camera.css';
import '../../src/signin/signin.css';
import '../../src/rooms/her/desk.css';
import '../../src/rooms/her/home/home.css';
import '../../src/rooms/her/board/boardPage.css';
import '../../src/rooms/chat/chat.css';
import '../../src/rooms/workshop/workshop.css';
import '../../src/rooms/workshop/pieces/chart.css';
import '../../src/rooms/workshop/pieces/interactive.css';
import '../../src/rooms/workshop/pieces/capture.css';
import '../../src/rooms/workshop/pieces/checklist.css';
import '../../src/rooms/project/project.css';
import '../../src/rooms/memory/memory.css';
import '../../src/rooms/household/household.css';
import '../../src/rooms/household/household-side.css';
import '../../src/rooms/devices/devices.css';
import '../../src/rooms/devices/plan.css';
import '../../src/rooms/devices/controls.css';
import '../../src/rooms/devices/write.css';
import '../../src/rooms/connections/connections.css';
import '../../src/rooms/connections/pick/pick.css';
import '../../src/rooms/connections/reach/reach.css';
import '../../src/rooms/connections/catalogue/catalogue.css';
import '../../src/rooms/spend/spend.css';
import '../../src/components/parts/person.css';
import '../../src/components/parts/errand.css';
import type { WorkItem } from '../../src/api/types';
import { NONE, priced, provider, response } from '../../src/rooms/spend/fixtures';
import { FACTS, PRINTS } from '../person/fixtures';
import { bracketGlb } from './glb';
import { connectionSettings } from './connectionSettings';
import { changeList, chatsAnswer, everyChat, CHAT_BENCH, FILED, KINDS_BODY, PROJECT_BENCH } from './chats';
import { ASKING, CONTROLS, CONVERSATION, glanceOf, PRINTERS, WORK } from '../desk/fixtures';

const q = new URLSearchParams(location.search);
// `pic` (`now` or `recorded`): a still picture from a camera on this page's card, fetched from `/api/screens/feed/picture/<screen>`,
// which whoever serves the harness answers.
if (q.get('pic')) setTimeout(() => void screenCard.read(), 800);
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const me = { id: 1, name: 'Sam Reed', household_id: 1, admin: true };
const at = '2026-11-27T10:00:00Z';
const BENCHES = ['Living room shelf', 'Garden irrigation', 'Kitchen refresh'].map((title, i) => (
  { id: i + 1, title, opened_at: at, closed_at: null, work: [], piece_count: 3, last_changed_at: at, thread: `bench-${i + 1}`, chat_count: i === 0 ? 2 : 1, bench_listed: true }));
const HOUSEHOLD = {
  id: 1, name: 'Reed household', timezone: 'Europe/London', profile: 'Sam and Jo live here with Kit and the cat.', profile_limit: 2000, locale: 'en-GB',
  unit_system: 'metric', clock: '24h', latitude: 51.5, longitude: -0.12,
};
const PEOPLE = { admins_from: 'ashley', people: [me, { id: 2, household_id: 1, name: 'Jo', admin: false }, { id: 3, household_id: 1, name: 'Kit', admin: false }] };

const spoken = (name: string) => ({ voice_id: name.toLowerCase(), name });
const WILLOW = spoken('Willow'), RIVER = spoken('River'), LINDEN = spoken('Linden');
/** `?voice=unreadable|unwired|gone|down|refused`; anything else lists, with River chosen. */
function householdVoice(method: string, init?: RequestInit): Response {
  const as = q.get('voice');
  if (as === 'down') return json({ code: 'unavailable', detail: '' }, 503);
  if (method === 'PUT' && as === 'refused') return json({ code: 'refused', reason: 'not_offered', detail: '' }, 422);
  if (as === 'unreadable' || as === 'unwired') return json({ chosen_voice: RIVER, shipped_voice: null, voices: [], listing: as });
  const sent = method === 'PUT' ? (JSON.parse(String(init?.body)) as { voice_id: string | null }).voice_id : RIVER.voice_id;
  const chosen = as === 'gone' ? { voice_id: 'ash', name: 'Ash' } : [RIVER, LINDEN].find((v) => v.voice_id === sent) ?? null;
  return json({ chosen_voice: chosen, shipped_voice: WILLOW, voices: [RIVER, LINDEN], listing: 'listed' });
}

const day = (h: number, m: number) => `2026-11-27T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00Z`;
const flags = { can_tap: false, can_undo: false };
const MORE: WorkItem[] = [
  { kind: 'reminder', id: 61, title: 'Give Miso his medicine', state: 'running', lane: 'doing', at: day(18, 0), repeats: true, method: null, ...flags },
  { kind: 'standing_errand', id: 62, title: 'Put the bins out', state: 'running', lane: 'doing', at: day(19, 0), repeats: true, method: 'check_calendar', ...flags },
  { kind: 'reminder', id: 63, title: 'Parcel arrived', state: 'waiting_on_you', lane: 'waiting', at: day(15, 0), repeats: false, ...flags },
  { kind: 'signin_waiting', id: 64, title: 'Jo is asking to sign in', state: 'waiting_on_you', lane: 'waiting', at: day(9, 0), repeats: false, ...flags },
];
const OFFERED: WorkItem[] = [
  { kind: 'proposal', id: 65, title: 'Remind you to descale the kettle on Sunday', state: 'waiting_on_you', lane: 'would_like', at: day(9, 30), conversation_id: CONVERSATION.conversation_id, repeats: false, can_tap: true, can_undo: false },
  { kind: 'proposal', id: 66, title: 'Watch for the seed catalogue to open its spring orders', state: 'waiting_on_you', lane: 'would_like', at: day(8, 40), conversation_id: CONVERSATION.conversation_id, repeats: false, can_tap: false, can_undo: false },
  { kind: 'proposal', id: 67, title: 'Turn the porch and hallway lights off at midnight on weeknights whenever nobody has come in or gone out for more than an hour, and leave them alone at weekends', state: 'waiting_on_you', lane: 'would_like', at: day(8, 5), conversation_id: 7, repeats: false, can_tap: false, can_undo: false },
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

const DEVICES = [
  { id: 1, name: 'Kitchen speaker', place: 'Kitchen', form: 'satellite', audience: 'present', medium: 'spoken', takes_controls: false },
  { id: 2, name: 'Garage speaker', place: 'Garage', form: 'other', audience: 'present', medium: 'spoken', takes_controls: false },
  { id: 3, name: 'Hallway tablet', place: 'Hallway', form: 'other', audience: 'household', medium: 'text', takes_controls: true },
  { id: 4, name: 'Household Discord', place: 'House', form: 'discord_server', audience: 'household', medium: 'text', takes_controls: false },
];
const KIND = { title: 'Home Assistant', what: 'the house', blurb: 'Lights, scenes and sensors.', connected: 'Connected.', removed: 'Removed.', holders: ['household'], most: 1, takes_address: true,
  address_placeholder: 'http://homeassistant.local:8123', secret_field: 'token', secret_label: 'Token', secret_noun: 'token', connect: 'pasted', set_up: true, has_settings: false, picks_catalogue_provider: false };
const KINDS = [{ name: 'home_assistant', ...KIND }, { name: 'calendar', ...KIND, title: 'Calendar', what: 'your events', blurb: 'Events and reminders.', connect: 'oauth', takes_address: false, holders: ['household', 'person'], most: 3 }];
const CONNECTIONS = [
  { id: 1, label: 'Home Assistant', kind: 'home_assistant', base_url: 'http://homeassistant.local:8123', added_by: me, added_at: at, checked_at: at, personal: false, scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false, can_change: true, description: '' },
  { id: 2, label: 'Calendar', kind: 'calendar', base_url: '', added_by: me, added_at: at, checked_at: at, personal: true, needs: 'reconnect', scopes: [], missing_scopes: [], resources: [], can_hand_over: true, can_take_back: false, can_change: true, description: '' },
];
const GOOGLE = { ...KIND, name: 'google', title: 'Google', what: 'your Google account', blurb: 'Mail and calendars.', connect: 'oauth', takes_address: false, holders: ['household', 'person'], has_settings: true };
const MAILBOX = { kind: 'mailbox', ref: 'sam.reed@example.com', name: 'sam.reed@example.com', shared: false };
const calendar = (name: string, shared = false) => ({ kind: 'calendar', ref: name, name, shared });
const DIARIES = [calendar('Sam Reed'), calendar('Family'), calendar('Holidays')];
const LONG = [calendar('Allotment watering rota, bin collection days and whose turn it is to walk the neighbours’ dog'),
  calendar('Kalender-für-die-Schulferien-und-Vereinstermine-2027-gemeinsam'), calendar('جدول مواعيد العائلة'), calendar('<b>Work</b>')];
/** `?google=mailbox|three|shared|long|house|noperm`: one Google connection, open its row with `#open-9`. */
function googleConnection(as: string) {
  const resources = as === 'mailbox' || as === 'noperm' ? [MAILBOX]
    : as === 'long' ? [...LONG, MAILBOX]
      : [DIARIES[0]!, MAILBOX, calendar('Family', as === 'shared'), DIARIES[2]!];
  return { id: 9, label: '', kind: 'google', base_url: 'https://www.googleapis.com', added_by: me, added_at: at, checked_at: at, personal: as !== 'house', needs: null,
    scopes: ['openid', 'https://www.googleapis.com/auth/userinfo.email', 'https://www.googleapis.com/auth/gmail.modify', ...(as === 'noperm' ? [] : ['https://www.googleapis.com/auth/calendar.readonly'])],
    missing_scopes: as === 'noperm' ? ['https://www.googleapis.com/auth/calendar.readonly'] : [],
    resources: resources.map((r) => ({ ...r, shared: r.shared || as === 'house' })), can_hand_over: false, can_take_back: false, can_change: true, description: '' };
}
const PORTS = { connection_id: 9, kind: 'google', revision: 1, values: [], updated_at: null, updated_by: null,
  settings: [{ key: 'ports_off', field: { type: 'port_switches', ports: ['calendar', 'mail'] }, decides: 'ports' }] };
const SPEND = response([
  provider('anthropic', 'Anthropic', {
    'chat.reply': { month: priced(1204, 38.4, { input_tokens: 1_204_331, output_tokens: 288_410, cache_read_tokens: 9_845_120, cache_write_tokens: 4_671_824 }) },
    'vision.describe': { month: { ...NONE, calls: 4, metered_calls: 0, unpriced_calls: 4 } },
  }, { estimate: { budget_usd: 60, spent_usd: 38.4, remaining_usd: 21.6, unpriced_calls: 4 } }),
  provider('openai', 'OpenAI', { 'chat.reply': { month: priced(212, 6.1) } }),
]);
const PERSONA = { sections: [{ section: 'manner', label: 'How I answer', shipped: 'Short sentences, warm and plain.', override: null, persona_version: 1, history: [] }], orphaned: [], body_limit: 2000, note_limit: 300 };

/** `?stream=offer|chat|waiting|fail`: her stream's open conversation as one that can be continued, is already a chat, waits
 * for her, or fails the press, under two earlier ones. A press that works leaves no open conversation, and the one it
 * continued is the newest earlier one. Without it, one waiting for her and none earlier. */
const STREAM = q.get('stream');
let continued = false;
const said = (id: number, author: string, text: string) => ({
  id, author, text, at: day(8, id % 60), follows: false, continued_on: null, attachment: null, speaker: author === 'person' ? me.name : null,
});
const past = (id: number, chat_id: number | null, lines: ReturnType<typeof said>[]) => ({
  id, kind: 'direct', state: 'closed', started_at: day(8, 0), last_activity_at: day(8, 30), channel: 'web', place: null,
  turn_count: lines.length, lines, chat_id, continuable: chat_id === null,
});
const PAST = [
  past(902, null, [said(21, 'person', 'What size was the shelf bracket?'), said(22, 'ashley', '180 by 120, in 4 mm steel.')]),
  past(901, 5, [said(11, 'person', 'Draft a note to the plumber.'), said(12, 'ashley', 'Done. It asks for a visit next week.')]),
];
const open = () => ({ ...CONVERSATION, turns: [...CONVERSATION.turns, ASKING].slice(0, STREAM === null || STREAM === 'waiting' ? 3 : 4),
  chat_id: STREAM === 'chat' ? 5 : null, continuable: STREAM !== null && STREAM !== 'chat' });
function streamAnswer(path: string, method: string): Response | null {
  if (method === 'POST' && /^\/api\/chat\/conversations\/\d+\/chat$/.test(path)) {
    if (STREAM === 'fail') return json({ code: 'unavailable', detail: '' }, 503);
    continued = true;
    return json({ id: 5, title: 'Shelf', bench_id: null, created_at: at, last_active_at: at });
  }
  if (path === '/api/chat/conversation') {
    return json(continued ? { thread: 'person:1:web', conversation_id: null, started_at: null, turns: [], chat_id: null, continuable: false } : open());
  }
  const kept = continued ? [past(CONVERSATION.conversation_id, 5, CONVERSATION.turns.map((t) => said(t.id, t.author, t.text))), ...PAST] : PAST;
  const earlier = STREAM === null ? [] : kept;
  if (path === '/api/chat/conversations') return json({ conversations: earlier, next: null });
  const one = /^\/api\/chat\/conversations\/(\d+)$/.exec(path);
  return one ? json(earlier.find((c) => c.id === Number(one[1]))) : null;
}

(window as unknown as { unanswered: string[] }).unanswered = [];

function answer(path: string, method: string, search = '', init?: RequestInit): Response {
  if (method === 'POST' && /^\/api\/chats\/\d+\/file$/.test(path)) {
    return q.get('refuse') ? json({ code: 'refused', reason: 'full', detail: 'the project refused it' }, 409) : json(FILED);
  }
  if (method === 'POST' && /^\/api\/chats\/\d+\/project$/.test(path)) return json({ ...FILED, bench_id: 31 });
  if (method === 'POST' && path === '/api/benches/31/undo-turn') {
    if (q.get('refuse')) return json({ code: 'refused', reason: 'changed_since', detail: 'nothing was undone', refused: [{ seq: 2, reason: 'changed_since' }] }, 409);
    for (const c of CHAT_BENCH.recent) c.undone_by ??= 20;
    return json({ undone_seqs: [3, 2] });
  }
  const asked = new URLSearchParams(search);
  const chats = method === 'GET' && path === '/api/chats' && !asked.has('project')
    ? everyChat(q.get('all'), asked.get('before'))
    : chatsAnswer(path, method, search);
  if (chats) return chats.status === 204 ? new Response(null, { status: 204 }) : json(chats.body, chats.status);
  if (path === '/api/screens/feed' && q.get('pic')) {
    return json({ feed: { camera_title: 'Front door', remaining_s: 90, handback_s: 6, raised_by: 'asked', raised_at: '2026-11-28T14:02:00Z',
      picture: q.get('pic'), data_channel: null, ice_servers: [] } });
  }
  if (path === '/harness/model.glb') return new Response(bracketGlb(), { headers: { 'content-type': 'model/gltf-binary' } });
  if (path === '/api/benches/31') return json(CHAT_BENCH);
  if (path === '/api/benches/1') return json(q.get('shelf') === 'none' ? { ...PROJECT_BENCH, shelf: [] } : PROJECT_BENCH);
  if (method === 'POST' && path === '/api/benches/31/commands') {
    if (q.get('tickfail')) return json({ code: 'unavailable', detail: '' }, 503);
    changeList(JSON.parse(String(init?.body)) as Parameters<typeof changeList>[0]);
  }
  if (method === 'POST' && path.endsWith('/commands')) return json({ seq: 20, piece_id: 42 });
  if (path === '/api/me') return q.has('signin') ? json({ code: 'unauthorized', detail: '' }, 401) : json({ person: me });
  if (path === '/api/health') return json({ status: 'ok', version: 'harness' });
  if (path === '/api/benches') return json({ benches: BENCHES });
  if (path === '/api/benches/closed') return json({ benches: [] });
  if (path === '/api/workshop/kinds') return json(KINDS_BODY);
  const stream = streamAnswer(path, method);
  if (stream) return stream;
  if (path === '/api/work') return json({ entries: [...WORK, ...MORE.filter((w) => !q.get('calm') || w.kind !== 'signin_waiting'), ...(q.get('offered') === 'none' ? [] : OFFERED)] });
  if (path === '/api/memory/facts') return json({ items: FACTS });
  if (path === '/api/memory/voice') return json({ prints: PRINTS });
  if (path === '/api/house/glance') {
    const cal = CALENDARS[q.get('cal') ?? ''];
    return json({ ...glanceOf(q.get('att') ?? 'needs'), ...skyOf(q.get('sky')), ...(cal && { calendar_connected: cal.connected, calendar: cal.events }) });
  }
  if (path === '/api/house/controls') return json({ controls: CONTROLS });
  if (path === '/api/house/printers') return json({ printers: PRINTERS });
  if (path === '/api/household') return json(HOUSEHOLD);
  if (path === '/api/household/voice') return householdVoice(method, init);
  if (path === '/api/household/quiet') return json({ quiet: { start: 22, end: 7, timezone: 'Europe/London' } });
  if (path === '/api/people') return json(PEOPLE);
  if (path === '/api/trust') return json(TRUST);
  if (path === '/api/devices') return json({ devices: DEVICES });
  const turns = q.get('turns');
  const offered = turns ? KINDS.map((k) => ({ ...k, has_settings: k.name === 'home_assistant' })) : KINDS;
  const google = q.get('google');
  if (google && path === '/api/connections/9/settings') return json(PORTS);
  if (google && path === '/api/connections/9/trust') return json({ ...TRUST, connection_id: 9, rows: [] });
  if (google && path === '/api/connections/9/settings/history') return json({ changes: [], next_before: null });
  if (path === '/api/connections') return json({ connections: google ? [googleConnection(google)] : CONNECTIONS.map((c) => (q.get('calm') ? { ...c, needs: null } : c)), offered: google ? [GOOGLE] : offered, can_connect: true });
  const house = turns ? connectionSettings(path, method, turns) : null;
  if (house) return json(house.body, house.status);
  if (path === '/api/accounts') return json({ accounts: [{ id: 1, system: 'discord', handle: 'samreed', unlinkable: true }], discord_linking: true });
  if (path === '/api/spend') return json(SPEND);
  if (method === 'PUT' && path.startsWith('/api/spend/budgets/')) return json({ budgets: [{ provider: 'anthropic', monthly_usd: 60 }] });
  if (path === '/api/persona') return json(PERSONA);
  if (path === '/api/lexicon') return json({ words: [{ real: 'Miso', spoken: 'Mee-so' }], most: 50 });
  (window as unknown as { unanswered: string[] }).unanswered.push(path);
  return json({ detail: 'not in the harness' }, 404);
}

if (q.get('shut')) Object.assign(CHAT_BENCH.bench, { closed_at: at });

if (q.get('long')) for (const p of CHAT_BENCH.pieces.filter((x) => x.kind === 'model')) p.title = 'Wall bracket with the curved rib and the thicker plate, for the living room shelf';

class QuietFeed extends EventTarget {
  onmessage = null;
  onerror = null;
  close(): void {}
}
(window as unknown as { EventSource: unknown }).EventSource = QuietFeed;

/** A rename of project 1, kept so the reads after it show the new title. */
function renamed(init?: RequestInit): void {
  const command = JSON.parse(String(init?.body)) as { type: string; title: string };
  if (command.type === 'rename') PROJECT_BENCH.bench.title = BENCHES[0]!.title = command.title;
}

const served = window.fetch.bind(window);
window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
  await new Promise((r) => setTimeout(r, 100));
  const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url, location.origin);
  if (url.pathname === '/api/benches/1/commands') renamed(init);
  if (url.pathname.endsWith('/pieces/50/capture')) return served(`/harness/capture${url.search}&name=${q.get('capture')}`, init);
  return answer(url.pathname, init?.method ?? 'GET', url.search, init);
};

if (q.get('away') === '1') setTimeout(() => benchChangedBy(2, 'her'), 1500);

render(
  <LocationProvider scope={/^\/(?!api\/)/}>
    <Shell />
  </LocationProvider>,
  document.getElementById('app')!,
);
