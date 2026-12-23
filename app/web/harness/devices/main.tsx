// The Devices room with no server behind it: `fetch` answers the device routes from made-up devices, and an add, a
// revoke, a satellite save, a controls switch or an unpin changes what the next read says. Query: `as` admin (default) or member;
// `pins` none or unreadable, else two pieces are pinned.
// Built by `node harness/devices/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import type { ListedDevice } from '../../src/api/types';
import { person } from '../../src/session/session';
import { DevicesRoom } from '../../src/rooms/devices/DevicesRoom';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/memory/memory.css';
import '../../src/rooms/devices/devices.css';
import '../../src/rooms/devices/plan.css';
import '../../src/rooms/devices/controls.css';
import '../../src/rooms/devices/write.css';

const q = new URLSearchParams(location.search);
const admin = (q.get('as') ?? 'admin') === 'admin';
person.value = { id: 1, household_id: 1, name: 'Maya', admin };

const dev = (id: number, name: string, place: string, form: ListedDevice['form'], medium: ListedDevice['medium'], audience: ListedDevice['audience'] = 'household', takes_controls = false): ListedDevice =>
  ({ id, name, place, form, medium, audience, takes_controls });
let devices: ListedDevice[] = [
  dev(1, 'Kitchen speaker', 'kitchen', 'satellite', 'spoken', 'present'),
  dev(2, 'Garage speaker', 'garage', 'other', 'spoken', 'present'),
  dev(3, 'Hall tablet', 'hallway', 'other', 'text', 'present', true),
  dev(4, 'Bench screen', 'garage', 'other', 'text'),
  dev(5, 'Household Discord', 'house', 'discord_server', 'text'),
  dev(6, 'The house', 'house', 'house', 'text'),
];
let sat = { host: 'satellite-kitchen', room_speaker: 'media_player.kitchen' as string | null };
let next = 7;
let pins = q.get('pins') === 'none' ? [] : [
  { piece_id: 1, label: 'Clock', pinned_here: true },
  { piece_id: 4, label: 'Conversation', pinned_here: false },
];

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const later = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function answer(path: string, init?: RequestInit): Promise<Response> {
  await later(100);
  const method = init?.method ?? 'GET';
  const body = init?.body ? JSON.parse(String(init.body)) : null;
  if (path === '/api/devices' && method === 'GET') return json({ devices });
  if (path === '/api/devices' && method === 'POST') {
    const added = dev(next++, body.name, body.place, 'other', body.medium, body.audience, body.takes_controls);
    devices = [...devices, added];
    return json({ listed: added, token: 'ashd_4Kq9-Tz2m-8Lw7-Rp3c-Vx6n-Hb5e' }, 201);
  }
  if (path === '/api/connections') return json({ connections: [{ id: 1, kind: 'home_assistant' }] });
  if (path.startsWith('/api/connections/1/catalogue'))
    return json({ entities: [{ entity_id: 'media_player.kitchen', name: 'Kitchen speaker', domain: 'media_player', device_class: null }, { entity_id: 'media_player.garage', name: 'Garage speaker', domain: 'media_player', device_class: null }] });
  const pin = /^\/api\/devices\/\d+\/pins(?:\/(\d+))?$/.exec(path);
  if (pin && q.get('pins') !== 'unreadable') {
    if (method === 'DELETE') pins = pins.filter((p) => p.piece_id !== Number(pin[1]));
    return json({ pins });
  }
  const one = /^\/api\/devices\/(\d+)(\/satellite|\/takes-controls)?$/.exec(path);
  if (one) {
    const id = Number(one[1]);
    if (one[2] === '/satellite' && !admin) return json({ code: 'admin_only' }, 403);
    if (one[2] === '/satellite' && method === 'GET') return json(id === 1 ? sat : { host: null, room_speaker: null });
    if (one[2] === '/satellite') {
      sat = { host: body.host, room_speaker: body.room_speaker };
      devices = devices.map((d) => (d.id === id ? { ...d, form: 'satellite' } : d));
      return json(sat);
    }
    if (one[2] === '/takes-controls') {
      devices = devices.map((d) => (d.id === id ? { ...d, takes_controls: body.takes } : d));
      return json(devices.find((d) => d.id === id));
    }
    if (method === 'DELETE') {
      if (!admin) return json({ code: 'admin_only' }, 403);
      devices = devices.filter((d) => d.id !== id);
      return new Response(null, { status: 204 });
    }
  }
  return json({ detail: 'not in the harness' }, 404);
}

window.fetch = (input: RequestInfo | URL, init?: RequestInit) =>
  answer(typeof input === 'string' ? input : input instanceof URL ? input.pathname : new URL(input.url).pathname, init);

render(<div class="room" style={{ position: 'relative', height: '100vh' }}><DevicesRoom /></div>, document.getElementById('app')!);
