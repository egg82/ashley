// The household room's people panel with no server behind it, in the room's side column: `fetch` answers the people and
// waiting-sign-in routes from a fixture and applies a change to it. Query: `as` admin (default) or member; `waiting` how
// many sign-ins are waiting (default 1), `dismissed` how many were dismissed (default 1); `do` steps run once it has read,
// `;`-separated (removal: `preview` what removing someone touches, `much` (default), `nothing`, `unknown` or `unread`;
// `long=1` gives the second person a very long name; `refuse=1` refuses a removal and a put-back), each `click:<selector>`, `pick:<selector>=<value>` or `type:<selector>=<value>`; `w` the column's width in px. Built by
// `node harness/people/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import type { Person, RemovalPreview, RemovedPerson, WaitingSignin } from '../../src/api/types';
import { PeoplePanel } from '../../src/rooms/household/PeoplePanel';
import { person } from '../../src/session/session';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/devices/devices.css';
import '../../src/rooms/connections/connections.css';
import '../../src/rooms/household/household.css';
import '../../src/rooms/household/household-side.css';
import '../../src/rooms/memory/memory.css';
import { answerRemoval } from './removal';

const q = new URLSearchParams(location.search);
const admin = q.get('as') !== 'member';
const HOUSEHOLD = 1;
let people: Person[] = [
  { id: 1, household_id: HOUSEHOLD, name: 'Maya', admin: true },
  { id: 2, household_id: HOUSEHOLD, name: 'Theo', admin: false },
  { id: 3, household_id: HOUSEHOLD, name: 'Iris', admin: false },
];
const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
const names = ['kestrel', 'osprey', 'merlin'];
let signins: WaitingSignin[] = [
  ...Array.from({ length: Number(q.get('waiting') ?? 1) }, (_, i): WaitingSignin =>
    ({ signin_id: `a1b2c3d4e5f${i}`, username: names[i] ?? `guest${i}`, last_tried_at: ago(14 + 50 * i), dismissed: false })),
  ...Array.from({ length: Number(q.get('dismissed') ?? 1) }, (_, i): WaitingSignin =>
    ({ signin_id: `0f9e8d7c6b5${i}`, username: 'ghost' + (i || ''), last_tried_at: ago(60 * 30), dismissed: true })),
];
if (q.get('long')) people[1] = { ...people[1]!, name: 'Theodosia Marguerite Featherstonehaugh-Vandersloot of the upstairs back bedroom' };
person.value = people[admin ? 0 : 1] ?? null;

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const later = (ms: number) => new Promise((r) => setTimeout(r, ms));
const denied = () => json({ code: 'admin_only', detail: '' }, 403);

async function answer(path: string, init?: RequestInit): Promise<Response> {
  await later(100);
  const method = init?.method ?? 'GET';
  const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
  const removal = answerRemoval(path, method, q, people, (next) => (people = next));
  if (removal) return removal;
  if (path === '/api/people' && method === 'GET') return json({ people, admins_from: 'app' });
  if (path === '/api/people' && method === 'POST') {
    if (!admin) return denied();
    const added: Person = { id: people.length + 1, household_id: HOUSEHOLD, name: String(body.name), admin: false };
    people = [...people, added];
    return json(added, 201);
  }
  if (path.startsWith('/api/signins/waiting') && method === 'GET') {
    if (path.includes('include_dismissed') && !admin) return denied();
    return json({ signins: signins.filter((s) => path.includes('include_dismissed') || !s.dismissed) });
  }
  const map = /^\/api\/signins\/waiting\/(\w+)\/map$/.exec(path);
  if (map && method === 'POST') {
    if (!admin) return denied();
    const target = typeof body.person_id === 'number' ? people.find((p) => p.id === body.person_id) : undefined;
    const made: Person = target ?? { id: people.length + 1, household_id: HOUSEHOLD, name: String(body.name), admin: false };
    if (!target) people = [...people, made];
    signins = signins.filter((s) => s.signin_id !== map[1]);
    return json(made);
  }
  const dismiss = /^\/api\/signins\/waiting\/(\w+)\/dismissed$/.exec(path);
  if (dismiss && method === 'PUT') {
    if (!admin) return denied();
    signins = signins.map((s) => (s.signin_id === dismiss[1] ? { ...s, dismissed: Boolean(body.dismissed) } : s));
    return new Response(null, { status: 204 });
  }
  const forget = /^\/api\/memory\/voice\/(\d+)$/.exec(path);
  if (forget && method === 'DELETE') return admin ? json({ deleted: 2 }) : denied();
  const discord = /^\/api\/accounts\/discord\/(\d+)$/.exec(path);
  if (discord && method === 'POST') return admin ? new Response(null, { status: 204 }) : denied();
  return json({ detail: 'not in the harness' }, 404);
}

window.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
  const u = typeof input === 'string' ? new URL(input, location.href) : input instanceof URL ? input : new URL(input.url);
  return answer(u.pathname + u.search, init);
};

const steps = (q.get('do') ?? '').split(';').filter(Boolean);
steps.forEach((step, i) => {
  setTimeout(() => {
    const [kind, rest = ''] = [step.slice(0, step.indexOf(':')), step.slice(step.indexOf(':') + 1)];
    if (kind === 'click') document.querySelector<HTMLElement>(rest)?.click();
    if (kind === 'type') {
      const [selector = '', value = ''] = rest.split('=');
      const el = document.querySelector<HTMLInputElement>(selector);
      if (el) {
        el.value = value;
        el.dispatchEvent(new Event('input', { bubbles: true }));
      }
    }
    if (kind === 'pick') {
      const [selector = '', value = ''] = rest.split('=');
      const el = document.querySelector<HTMLSelectElement>(selector);
      if (el) {
        el.value = value;
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }
  }, 700 + 500 * i);
});

render(<div class="set hh" style={`max-width:${q.get('w') ?? 340}px;margin:0;padding:16px`}><PeoplePanel /></div>, document.getElementById('app')!);
