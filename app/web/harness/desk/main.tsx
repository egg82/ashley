// Her room as the Desk with no server behind it, for looking at the columns: `fetch` answers the routes it reads from
// `fixtures.ts`, and the board's and the house's actions go through the real client. Query: `att` needs (default), zero
// or unknown for the glance; bench 5 (`Balcony watering`) opens on its pieces, and what is sent on it lands in `window.sent`; `controls=fail`, `work=fail` and `printers=fail` fail those reads; `undo` undone (default), waiting_on_you or
// gone for what an Undo answers; `talk=on` adds a later line, so the errand her last line brought up folds to its chip, and `talk=asks` a line of hers asking with choices (what a tap sends lands in `window.sent`); `errand=asks` gives errand 38's card a check's question; `click` selectors, `|`-separated, to click in turn once it has read. Built by
// `node harness/desk/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import { LocationProvider } from 'preact-iso';
import { HerRoom } from '../../src/rooms/her/HerRoom';
import { person, status } from '../../src/session/session';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/her/chat.css';
import '../../src/kiosk/kiosk.css';
import '../../src/rooms/her/desk.css';
import '../../src/rooms/her/home/home.css';
import '../../src/rooms/workshop/workshop.css';
import '../../src/rooms/memory/memory.css';
import '../../src/components/parts/person.css';
import '../../src/components/parts/errand.css';
import { FACTS, PRINTS } from '../person/fixtures';
import { benchOf, KINDS, talkOf } from '../fixtures';
import { ASKING, CONTROLS, CONVERSATION, CONVERSATION_ID, ERRANDS, LATER, QUESTION, glanceOf, PRINTERS, WORK, turn } from './fixtures';

const q = new URLSearchParams(location.search);
let work = WORK;
/** What was sent on the person's thread and her answer, read back as stored turns. */
const said: ReturnType<typeof turn>[] = [];

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
const later = (ms: number) => new Promise((r) => setTimeout(r, ms));

function act(path: string, method: string): Response | null {
  const watch = /^\/api\/work\/watches\/(\d+)$/.exec(path);
  if (watch && method === 'DELETE') {
    work = work.filter((i) => !(i.kind === 'watch' && i.id === Number(watch[1])));
    return json({ id: Number(watch[1]) });
  }
  const hold = /^\/api\/work\/watches\/(\d+)\/(pause|resume)$/.exec(path);
  if (hold && method === 'POST') {
    const state = hold[2] === 'pause' ? 'on_hold' : 'running';
    work = work.map((i) => (i.kind === 'watch' && i.id === Number(hold[1]) ? { ...i, state } : i));
    return json({ id: Number(hold[1]), on_hold: state === 'on_hold' });
  }
  const undo = /^\/api\/work\/actions\/(\d+)\/undo$/.exec(path);
  if (undo && method === 'POST') {
    const how = (q.get('undo') ?? 'undone') as 'undone' | 'waiting_on_you' | 'gone';
    work = work.map((i) => (i.kind === 'action' && i.id === Number(undo[1]) ? { ...i, can_undo: false, undone: { at: new Date().toISOString(), how } } : i));
    return json({ id: Number(undo[1]), how, conversation_id: how === 'waiting_on_you' ? CONVERSATION_ID : null });
  }
  if (path === '/api/chat/agree' && method === 'POST') return json({ detail: 'gone' }, 409);
  const reminder = /^\/api\/reminders\/(\d+)$/.exec(path);
  if (reminder && method === 'DELETE') {
    work = work.filter((i) => !(i.kind === 'open_errand' && i.id === Number(reminder[1])));
    return json({ id: Number(reminder[1]) });
  }
  return null;
}

/** When the person confirmed what she assumed on errand 38; `errand=confirmed` starts it confirmed. */
let confirmedAt: string | null = q.get('errand') === 'confirmed' ? new Date(Date.now() - 2 * 3600_000).toISOString() : null;

/** An errand's card by its ref; `errand=fail` fails the read and `errand=pruned` has the prune take its first checks.
 * Confirming what she assumed on errand 38 holds for the page's life. */
function errandAnswer(path: string, method: string): Response | null {
  const confirm = /^\/api\/work\/errands\/open_errand\/(\d+)\/confirm$/.exec(path);
  if (confirm && method === 'POST') confirmedAt ??= new Date().toISOString();
  const card = confirm ? ['', 'open_errand', confirm[1]] : /^\/api\/work\/errands\/(errand|open_errand)\/(\d+)$/.exec(path);
  if (!card) return null;
  if (q.get('errand') === 'fail') return json({ code: 'unavailable' }, 503);
  const found = ERRANDS[`${card[1]}:${card[2]}`];
  if (!found) return json({ code: 'not_found' }, 404);
  const confirmed = found.assumed.length > 0 ? { ...found, assumed_confirmed_at: confirmedAt } : found;
  const read = q.get('errand') === 'asks' && card[2] === '38' ? { ...confirmed, question: QUESTION } : confirmed;
  return json(q.get('errand') === 'pruned' ? { ...read, earlier_pruned: true, errand_checks: read.errand_checks.slice(2) } : read);
}

/** Bench 5 as the bench fixtures have it, with the pieces and the talk of the workshop harness. */
function benchAnswer(path: string, method: string, init?: RequestInit): Response | null {
  if (path === '/api/workshop/kinds') return json(KINDS);
  const bench = { ...benchOf(6).bench, id: 5, thread: 'bench-5' };
  if (path === '/api/benches/5') return json({ ...benchOf(6), bench });
  if (path === '/api/benches/5/conversation') return json({ ...talkOf(6), thread: 'bench-5' });
  if (path === '/api/benches/5/messages' && method === 'POST') {
    (window as unknown as { sent: unknown[] }).sent.push(JSON.parse(String(init?.body)));
    return json({ body: 'Shorter, then: I took out the second paragraph.', follows: false });
  }
  return null;
}

async function answer(path: string, init?: RequestInit): Promise<Response> {
  await later(150);
  const method = init?.method ?? 'GET';
  const done = act(path, method);
  if (done) return done;
  if (path === '/api/benches' && method === 'POST') return json({ id: 7, title: 'cat.jpg' });
  if (path === '/api/benches/7/files') return q.get('drop') === 'refuse' ? json({}, 415) : json({ applied: { piece_id: 3 } });
  if (path === '/api/benches/7/close' && method === 'POST') return json({ id: 7, title: 'cat.jpg' });
  if (path === '/api/benches/7/messages') { await later(q.get('drop') === 'slow' ? 4000 : 0); return json({ body: 'Got it.', follows: false }); }
  const onBench = benchAnswer(path, method, init) ?? errandAnswer(path, method);
  if (onBench) return onBench;
  if (path === '/api/chat/messages' && method === 'POST') {
    const sent = JSON.parse(String(init?.body)) as { text: string };
    (window as unknown as { sent: unknown[] }).sent.push(sent);
    said.push(turn(20 + said.length, 'person', sent.text, 63), turn(21 + said.length, 'ashley', 'Booked for Thursday at 9:00.', 63));
    return json({ conversation_id: CONVERSATION_ID, body: 'Booked for Thursday at 9:00.', follows: false });
  }
  const extra = [...(q.get('talk') === 'on' ? [LATER] : q.get('talk') === 'asks' ? [ASKING] : []), ...said];
  if (path === '/api/chat/conversation') return json({ ...CONVERSATION, turns: [...CONVERSATION.turns, ...extra] });
  if (path.startsWith('/api/chat/conversations')) return json({ conversations: [], next: null });
  if (path === '/api/work') return q.get('work') === 'fail' ? json({ code: 'unavailable' }, 503) : json({ entries: work });
  if (path === '/api/memory/facts') return json({ items: FACTS });
  if (path === '/api/memory/voice') return json({ prints: PRINTS });
  if (path === '/api/house/glance') return json(glanceOf(q.get('att') ?? 'needs'));
  if (path === '/api/house/controls') return q.get('controls') === 'fail' ? json({ code: 'unavailable' }, 503) : json({ controls: CONTROLS });
  if (path === '/api/house/printers') return q.get('printers') === 'fail' ? json({ code: 'unavailable' }, 503) : json({ printers: PRINTERS });
  if (path === '/api/house/attention/fix' && method === 'POST') return json({ done: true });
  if (path.startsWith('/api/house/controls/') && method === 'POST') return json({ done: !path.endsWith('all-off') });
  return json({ detail: 'not in the harness' }, 404);
}

window.fetch = (input: RequestInfo | URL, init?: RequestInit) =>
  answer(typeof input === 'string' ? input : input instanceof URL ? input.pathname : new URL(input.url).pathname, init);

person.value = { id: 1, name: 'Maya', household_id: 1, admin: false };
status.value = 'signed-in';
(window as unknown as { sent: unknown[] }).sent = [];

(q.get('click')?.split('|') ?? []).forEach((selector, i) => setTimeout(() => document.querySelector<HTMLElement>(selector)?.click(), 900 + i * 400));

render(
  <LocationProvider>
    <div id="field" />
    <header class="topbar"><div class="spacer" /></header>
    <section class="room on" data-room="her" aria-label="Ashley"><HerRoom /></section>
  </LocationProvider>,
  document.getElementById('app')!,
);
