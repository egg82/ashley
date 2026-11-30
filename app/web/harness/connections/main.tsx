// A Discord connection's and a Home Assistant connection's opened rows with no server behind them: `fetch` answers the
// pick routes from a fixture, and a save changes what the next read says. Query: `who` admin (default) or member; `bot`
// ok (default) or down (Discord cannot be asked); `set` none (default) or set (a server and channel already chosen);
// `house` none (default) or set. Built by `node harness/connections/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import type { TrustSettings } from '../../src/api/types';
import { ReachRow } from '../../src/rooms/connections/reach/ReachRow';
import { opened } from '../../src/rooms/connections/reach/state';
import { person } from '../../src/session/session';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/devices/devices.css';
import '../../src/rooms/connections/connections.css';
import '../../src/rooms/connections/reach/reach.css';
import '../../src/rooms/connections/pick/pick.css';

const q = new URLSearchParams(location.search);
const admin = (q.get('who') ?? 'admin') === 'admin';
person.value = { id: 1, household_id: 1, name: 'Alana', admin } as never;

let choice = q.get('set') === 'set' ? { server_id: '1234567890123456789', home_channel_id: '1234567890123456791' } : { server_id: null, home_channel_id: null };
const devices = [
  { id: 1, name: 'Kitchen speaker', place: 'Kitchen', form: 'satellite', audience: 'household', medium: 'spoken', takes_controls: false },
  { id: 2, name: 'Hallway tablet', place: 'Hall', form: 'other', audience: 'household', medium: 'text', takes_controls: true },
  { id: 3, name: 'Home Assistant', place: '', form: q.get('house') === 'set' ? 'house' : 'other', audience: 'household', medium: 'text', takes_controls: false },
  { id: 4, name: 'Garage screen', place: 'Garage', form: 'other', audience: 'household', medium: 'text', takes_controls: false },
];
const SERVERS = [{ discord_id: '1234567890123456789', name: 'Household Discord' }, { discord_id: '1234567890123456790', name: 'Garage projects' }];
const CHANNELS = [{ discord_id: '1234567890123456791', name: 'ashley' }, { discord_id: '1234567890123456792', name: 'general' }, { discord_id: '1234567890123456793', name: 'house' }];

let trust: TrustSettings = {
  connection_id: null, revision: 1, updated_at: '2026-11-26T18:00:00Z',
  rows: [{ kind: 'reminders', label: 'Set, change or cancel reminders', value: 'offer', locked: null, can_loosen: true, shipped: 'act' }],
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const later = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function answer(path: string, search: string, init?: RequestInit): Promise<Response> {
  await later(150);
  const down = q.get('bot') === 'down';
  if (path === '/api/devices') return json({ devices });
  const trusted = path.match(/^\/api\/connections\/(\d+)\/trust$/);
  if (trusted) {
    if (init?.method === 'PUT') {
      const picks = (JSON.parse(String(init.body)) as { picks: { kind: string; value: 'act' | 'offer' }[] }).picks;
      trust = { ...trust, revision: trust.revision + 1, rows: trust.rows.map((r) => ({ ...r, value: picks.find((p) => p.kind === r.kind)?.value ?? r.value })) };
    }
    return json({ ...trust, connection_id: Number(trusted[1]) });
  }
  if (path === '/api/connections/5/discord' && init?.method === 'PUT') {
    choice = JSON.parse(String(init.body));
    return json(choice);
  }
  if (path === '/api/connections/5/discord') return json(choice);
  if (path === '/api/connections/5/discord/servers') return down ? json({ code: 'unavailable' }, 503) : json({ names: SERVERS });
  if (path === '/api/connections/5/discord/channels') {
    const server = new URLSearchParams(search).get('server');
    return down ? json({ code: 'unavailable' }, 503) : json({ names: server === SERVERS[0]?.discord_id ? CHANNELS : CHANNELS.slice(1, 2) });
  }
  if (path === '/api/connections/6/house-device' && init?.method === 'PUT') {
    const id = JSON.parse(String(init.body)).device_id;
    devices.forEach((d) => { if (d.id === id) d.form = 'house'; });
    return json({ device_id: id });
  }
  return json({ detail: 'not in the harness' }, 404);
}

window.fetch = (input: RequestInit | RequestInfo | URL, init?: RequestInit) => {
  const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : (input as Request).url, location.href);
  return answer(url.pathname, url.search, init);
};

const kind = (name: string, title: string, what: string): never => ({
  name, title, what, blurb: '', connected: '', removed: '', holders: ['household'], most: 1, takes_address: false, address_placeholder: '',
  secret_field: 'token', secret_label: '', secret_noun: 'token', connect: 'pasted', set_up: true, has_settings: false,
}) as never;
const connection = (id: number, label: string, k: string, base: string): never => ({
  id, label, kind: k, base_url: base, added_by: { id: 1, household_id: 1, name: 'Alana', admin: true }, added_at: '2026-11-01T10:00:00Z',
  checked_at: '2026-11-28T10:00:00Z', personal: false, scopes: [], missing_scopes: [], resources: [], can_hand_over: false, can_take_back: false,
  can_change: admin, description: '',
}) as never;

const which = q.get('open') ?? 'discord';
opened.value = which === 'discord' ? 5 : 6;
render(
  <div class="set cn rr-room" style="padding:24px"><div class="rr-layout" style="display:block"><div class="rr-main">
    <section class="rr-group"><h2 class="rr-head">Talking</h2>
      {which === 'discord' && <ReachRow c={connection(5, '', 'discord', 'https://discord.com/api')} kind={kind('discord', 'Discord', 'her Discord bot')} />}
      {which === 'house' && <ReachRow c={connection(6, 'house', 'home_assistant', 'http://homeassistant.local:8123')} kind={kind('home_assistant', 'Home Assistant', 'the house')} />}
    </section></div></div></div>,
  document.getElementById('app')!,
);

const click = q.get('click');
if (click) setTimeout(() => document.querySelector<HTMLElement>(click)?.click(), 700);
