// The chats the shell harness answers: a loose list, and chat 5 ("Wall shelf bracket") with a bench of its own and two
// conversations, a document under a turn of the older one, a 3D model and a code piece under her turn of the newer, and a second version of the model
// (made by the person, from the first) under their turn after it, then her
// answer. A link put into a chat lands after that in chat 5. Chat 6 has no conversation and no bench.
import { simulated } from './sims';

const at = (day: number, time: string) => `2026-12-${String(day).padStart(2, '0')}T${time}:00Z`;
const turn = (id: number, author: 'person' | 'ashley', text: string, when: string, piece_ids: number[] = []) => ({
  id, author, text, at: when, follows: false, continued_on: null, attachment: null, runs: [], looks: [], working: false, agree: null,
  voiced: false, piece_ids, brought_up: [], searched: [], answer_choices: [], unmeasured_figures: [],
});
const summary = (id: number, title: string, day: number, bench_id: number | null = null) => (
  { id, title, bench_id, created_at: at(day, '09:00'), last_active_at: at(day, '10:30'), last_line: null, results: 0 });

/** A loose chat's bench, once filed into project 1, answers as it. */
export const FILED = summary(5, 'Wall shelf bracket', 20, 1);

export const CHATS = [
  { ...summary(5, 'Wall shelf bracket', 20, 31), results: 5 }, { ...summary(4, 'Espresso grinder dial-in', 19), results: 1 }, summary(3, 'Radiator clearance', 17),
  summary(2, "Miso's feeding plan", 14), summary(1, 'Saturday bike route', 9),
];

const row = (id: number, title: string, day: number, said_by: 'person' | 'ashley', text: string, results: number) => (
  { ...summary(id, title, day, 1), last_line: { said_by, text }, results });

/** Project 1's chats, newest activity first: a long line of hers, one result; the person's line, many; one with no turn. */
export const PROJECT_CHATS = [
  row(9, 'Oak finish & weight', 21, 'ashley', 'Two coats of **hardwax oil** will do; let the first dry overnight, then weigh a board before and after so the load figure includes it.', 1),
  row(8, 'Wall shelf bracket', 20, 'person', 'Good. I made the plate thicker, and I will print it tonight.', 5),
  summary(10, 'Stud finder notes', 18, 1),
];

const KINDS = [
  { name: 'document', family: 'stored', label: 'Document', max_chars: 20000, format: 'markdown', language: null },
  { name: 'code', family: 'stored', label: 'Code', max_chars: 20000, format: 'code', language: 'python' },
  { name: 'model', family: 'stored', label: '3D model', max_chars: 20000, format: 'code', language: 'build123d' },
  { name: 'site', family: 'stored', label: 'Site', max_chars: 2000, format: 'site', language: null },
  { name: 'video', family: 'stored', label: 'Video', max_chars: 2000, format: 'video', language: null },
  { name: 'image', family: 'large', label: 'Image', max_chars: 2000, format: 'image', language: null },
  { name: 'capture', family: 'stored', label: 'Capture', max_chars: 20000, format: 'capture', language: null },
  { name: 'interactive', family: 'stored', label: 'Interactive', max_chars: 50000, format: 'interactive', language: null },
  { name: 'checklist', family: 'stored', label: 'Checklist', max_chars: 20000, format: 'checklist', language: null },
];
const LINK_KINDS = [{ name: 'part_of', label: 'Part of' }, { name: 'depends_on', label: 'Depends on' }, { name: 'version_of', label: 'Version of' }];
export const KINDS_BODY = { kinds: KINDS, link_kinds: LINK_KINDS, max_pieces: 40, title_max_chars: 80, run_languages: ['python'], run_max_chars: 20000, work_kinds: [], max_work_kinds: 3 };

const piece = (id: number, kind: string, title: string, body: string, extra: object = {}) => ({
  id, kind, title, body, piece_version: 1, placement: { order: id }, changed_by: id, changed_at: at(20, '10:20'), changed_author: 'ashley',
  changed_person_id: null, last_run: null, simulations: [], automation: null, video: null, reader: null, pointer: null, line_pointer: null, region_pointer: null, part_pointer: null, file: null, site: null,
  recipe: null, wake: null, outside: false, version_number: 1, version_of: null, ...extra,
});

// The bracket's two parts as its run reported them, in millimetres with Z up (`glb.ts` draws the same two boxes).
const REPORT = {
  parts: [
    { name: 'wall plate', role: 'printed', form: null, volume: 68800, bbox_min: [0, -40, 0], bbox_max: [215, 0, 8] },
    { name: 'rib', role: 'printed', form: null, volume: 49280, bbox_min: [0, -40, 0], bbox_max: [8, 0, 154] },
  ],
  triangles: 24, checks: [], overlaps: [], overlap_parts_skipped: 0, print: null,
};

const OUTPUT = {
  run_outcome: 'ran', exit_code: 0, stdout: '', stderr: '', output_cut: false, report: REPORT,
  files: {}, files_left_out: [], artifacts: [{ name: 'out/model.glb', size_bytes: 1200, media_type: 'model/gltf-binary', url: '/harness/model.glb', expires_at: null }],
};

/** Checklist 48's items as `?list=` has them: part done, or `open`, `done` or `long`. */
function listed(as: string | null): string {
  const long = 'Brackets, the heavy steel ones with the curved rib, two of them plus a spare in case the first print of the plate warps';
  const items = [
    { id: 1, group: 'From the shop', text: as === 'long' ? long : 'Steel brackets', how_much: as === 'long' ? '2, and a spare if they are in stock' : '2', done: true },
    { id: 2, group: 'From the shop', text: as === 'long' ? 'wall_anchor_sleeve_'.repeat(5) : 'Wall anchors', how_much: '8', done: false },
    { id: 3, group: 'From the shop', text: 'Hardwax oil', how_much: '750 ml', done: false },
    { id: 4, group: 'Before drilling', text: 'Find the studs', done: true },
    { id: 5, group: 'Before drilling', text: 'Check for pipes and wires behind the wall', done: false },
    { id: 6, text: 'Borrow the long level from Alana', done: false },
  ];
  return JSON.stringify({ items: items.map((i) => (as === 'open' || as === 'done' ? { ...i, done: as === 'done' } : i)) });
}

/** Piece 43 with `?lines=12-18` highlighted: a script longer than its card, line 3 wider than a phone. */
function scripted(as: string | null) {
  const [first, last] = (as ?? '').split('-').map(Number);
  const lines = Array.from({ length: 60 }, (_, i) => `load_${i + 1} = drop_mm(${i + 1})`);
  lines[2] = '# The plate is the part that bends first: doubling the load doubles the drop, but two more millimetres of plate roughly halve it.';
  return as === null ? {} : { body: lines.join('\n'), line_pointer: { seq: 8, first, last: last ?? first } };
}

// Piece 49's pictures, as `?picture=` names them; `rotated` is a JPEG stored 300 by 200 and tagged to be shown turned,
// its red block top right as seen.
const drawn = (w: number, h: number) => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><rect width="100%" height="100%" fill="#3c5a8c"/><rect width="20%" height="20%" x="80%" fill="#c82828"/><circle cx="50%" cy="50%" r="10%" fill="#e6e6e6"/></svg>`)}`;
const PICTURES: Record<string, string> = {
  wide: drawn(1600, 500), tall: drawn(500, 1400),
  rotated: 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/4QAiRXhpZgAATU0AKgAAAAgAAQESAAMAAAABAAYAAAAAAAD/2wBDAAoHBwgHBgoICAgLCgoLDhgQDg0NDh0VFhEYIx8lJCIfIiEmKzcvJik0KSEiMEExNDk7Pj4+JS5ESUM8SDc9Pjv/2wBDAQoLCw4NDhwQEBw7KCIoOzs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozv/wAARCADIASwDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDn6KKK8k/QAooooAKKKKACg0UGuzBf7xH5/keXm/8AuU/l+aEooor6I+ECiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAWiiivkT9PCiiigAooooAKDRQa7MF/vEfn+R5eb/wC5T+X5oSiiivoj4QKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigBaKKK+RP08KKKKACiiigAoNFBrswX+8R+f5Hl5v/ALlP5fmhKKKK+iPhAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKAFoozRmvnfqWI/l/FH3f8Aa+C/n/B/5BRRmjNH1LEfy/ig/tfBfz/g/wDIKKM0Zo+pYj+X8UH9r4L+f8H/AJBQaM0ldGFwtanWUpLT5djgzHMcLWwsqdOV27dH3XkFFFFe0fJhRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAV7nXhle51x4rob0eoUUUVxnQFFFFABRRRQBynxE/wCQBB/19L/6A9eb16R8RP8AkAQf9fS/+gPXm9ejh/gOSr8QUUUVuZhRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAV7nXhle51x4rob0eoUUUVxnQFFFFABRRRQBynxE/5AEH/X0v/oD15vXpHxE/5AEH/X0v/oD15vXo4f4Dkq/EFFFFbmYUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFe514ZV7+3NX/wCgre/+BD/41hWpOpaxpTnynstFeNf25q//AEFb3/wIf/Gj+3NX/wCgre/+BD/41j9Vfc09sux7LRXjX9uav/0Fb3/wIf8Axo/tzV/+gre/+BD/AONH1V9w9sux7LRXjX9uav8A9BW9/wDAh/8AGj+3NX/6Ct7/AOBD/wCNH1V9w9sux3XxE/5AEH/X0v8A6A9eb1ZudSv7yMR3V7cToDuCyyswB9cE+9Vq6aUOSNjGcuZ3CiiitCQooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKAP/Z',
};

/** Piece 49, an image, when `?picture=` asks for one, with `?region=x,y,w,h` outlined. */
function pictured(params: URLSearchParams) {
  const url = PICTURES[params.get('picture') ?? ''];
  if (!url) return [];
  const [x, y, w, h] = (params.get('region') ?? '').split(',').map(Number);
  return [piece(49, 'image', 'Stud wall photo', '{}', {
    file: { name: 'stud-wall.jpg', media_type: 'image/jpeg', size_bytes: 84000, image: true, url, expires_at: null },
    region_pointer: params.has('region') ? { seq: 12, x, y, w, h } : null,
  })];
}

/** Piece 50, a capture, when `?capture=` names one (`captures.py`). */
const captured = (name: string | null) => (name === null ? [] : [piece(50, 'capture', 'Trace from the bench', JSON.stringify({ file: 51 }))]);

const PAGES: Record<string, [string, string]> = {
  calc: ['Gap under the shelf', `<style>label { display: block; margin: 0 0 6px; } input { width: 100%; } output { display: block; font-size: 28px; margin: 12px 0; } svg { width: 100%; height: 150px; }</style>
<label for="gap">Gap between brackets: <b id="mm">600 mm</b></label><input id="gap" type="range" min="200" max="1200" step="50" value="600">
<output id="drop"></output><svg viewBox="0 0 300 100" preserveAspectRatio="none"><path id="sag" fill="none" stroke="var(--accent)" stroke-width="4"/></svg><p style="color: var(--muted)">A longer gap drops more, fast.</p>
<script>const draw = () => { const g = +gap.value, d = 0.72 * (g / 600) ** 3; mm.textContent = g + ' mm'; drop.textContent = d.toFixed(2) + ' mm drop'; sag.setAttribute('d', 'M10 20 Q150 ' + Math.min(180, 20 + d * 40) + ' 290 20'); }; gap.oninput = draw; draw();</script>`],
  anim: ['A swinging weight', `<canvas id="c" style="width: 100%; height: 280px"></canvas><button id="p" style="font: inherit; padding: 6px 14px">Pause</button>
<script>const x = c.getContext('2d'); let t = 0, on = true; p.onclick = () => { on = !on; p.textContent = on ? 'Pause' : 'Run'; };
const ink = getComputedStyle(document.documentElement).getPropertyValue('--accent');
(function step() { c.width = c.clientWidth; c.height = c.clientHeight; if (on) t += 0.03; const a = Math.sin(t) * 0.7, px = c.width / 2 + Math.sin(a) * 200, py = 20 + Math.cos(a) * 200;
x.strokeStyle = x.fillStyle = ink; x.lineWidth = 3; x.beginPath(); x.moveTo(c.width / 2, 20); x.lineTo(px, py); x.stroke(); x.beginPath(); x.arc(px, py, 18, 0, 7); x.fill(); requestAnimationFrame(step); })();</script>`],
  broken: ['Bracket spacing', '<p>Pick a spacing.</p><input type="range"><script>const = 3</script>'],
};

/** Pieces 45 to 47 when `?page=` names them (`calc`, `anim`, `broken`, comma separated); `?marked=1` as written from outside words. */
export function paged(params: URLSearchParams) {
  return (params.get('page') ?? '').split(',').filter((n) => PAGES[n]).map((n, i) => (
    piece(45 + i, 'interactive', PAGES[n]![0], PAGES[n]![1], { outside: params.has('marked') })));
}

const SIM = simulated(new URLSearchParams(location.search).get('sim'));

const PIECES = [
  ...captured(new URLSearchParams(location.search).get('capture')),
  ...pictured(new URLSearchParams(location.search)),
  ...paged(new URLSearchParams(location.search)),
  piece(48, 'checklist', 'Shelf shopping and steps', listed(new URLSearchParams(location.search).get('list'))),
  piece(41, 'document', 'Load notes',
    '## What a shelf this size carries\n\nWith an **8 mm plate** the bracket holds about 45 kg before it drops more than 1 mm.\n\n- Curved rib: 14 mm more clearance\n- Two anchors per bracket, into the stud\n- Keep the plate flat; the rib is the part that bends'),
  piece(42, 'model', 'Wall bracket', 'from build123d import *\nshow(Box(215, 154, 8))', {
    last_run: { run_id: 3, piece_version: 1, started_at: at(20, '10:20'), finished_at: at(20, '10:21'), run_output: OUTPUT },
    part_pointer: { seq: 7, part: 'rib' }, ...SIM }),
  piece(44, 'model', 'Wall bracket', 'from build123d import *\nshow(Box(215, 154, 10))', { version_number: 2, version_of: 42, changed_author: 'person', changed_person_id: 1, ...SIM }),
  piece(43, 'code', 'Drop at 45 kg',
    'def drop_mm(load_kg, plate_mm=8, rib=True):\n    stiff = plate_mm ** 3 * (1.35 if rib else 1.0)\n    return load_kg * 120 / stiff\n\nprint(round(drop_mm(45), 2))', scripted(new URLSearchParams(location.search).get('lines'))),
];

const save = (id: number, bench_id: number, piece_id: number, newest_id: number, day: number) => (
  { id, bench_id, piece_id, newest_id, saved_at: at(day, '11:00'), chat_id: bench_id === 31 ? 5 : null });
/** What is saved: the load notes and the bracket (whose newest version is the thicker plate) of the chat's bench, and a cut list and a finishing schedule of project 1. */
const SAVES = [...(new URLSearchParams(location.search).has('page') ? [save(10, 31, 45, 45, 20)] : []), save(9, 31, 42, 44, 20), save(8, 31, 41, 41, 19), save(7, 1, 11, 11, 15), save(6, 1, 14, 14, 14)];

/** Her adds under the two turns that made results; the older one has since been undone. */
const added = (seq: number, by_turn: number, piece_id: number, undone_by: number | null = null) => (
  { seq, at: at(20, '10:16'), author: 'ashley', person_id: null, type: 'add', outcome: 'accepted', piece_id, by_turn, undone_by });
const LOG = [added(1, 501, 41, 4), added(2, 503, 42), added(3, 503, 43)];

export const CHAT_BENCH = {
  bench: { id: 31, title: 'Wall shelf bracket', opened_at: at(20, '09:00'), closed_at: null, work: [], piece_count: 4, last_changed_at: at(20, '10:20'), thread: 'bench-31', bench_listed: false },
  pieces: PIECES, recent: LOG, asks: [], undo_next: null, shelf: [], links: [{ from_id: 43, kind: 'depends_on', to_id: 41 }], saved: SAVES.filter((s) => s.bench_id === 31),
};

/** Project 1, with a document saved on it and no chat. */
export const PROJECT_BENCH = {
  bench: { id: 1, title: 'Living room shelf', opened_at: at(10, '09:00'), closed_at: null, work: ['Woodworking', '3D printing'], piece_count: 1, last_changed_at: at(15, '10:20'), thread: 'bench-1', bench_listed: true },
  pieces: [piece(11, 'document', 'Shelf cut list', '- 3 x 1400 mm oak\n- 6 brackets'),
    piece(13, 'document', 'Finishing schedule', '- Sand to 180'),
    piece(14, 'document', 'Finishing schedule for the living room shelf, oak boards and both steel brackets', '- Sand to 240', { version_number: 2, version_of: 13 })],
  recent: [], asks: [], undo_next: null, links: [],
  shelf: [piece(12, 'code', 'Old sag estimate', 'print(1.9)', { changed_author: 'person', changed_person_id: 1 })],
  saved: SAVES.filter((s) => s.bench_id === 1),
};

const OLDER = {
  id: 52, state: 'closed', started_at: at(19, '16:00'), last_activity_at: at(19, '16:10'), turns: [
    turn(501, 'person', 'How much can a bracket this size hold on a shelf?', at(19, '16:00')),
    turn(502, 'ashley', 'Around 45 kg before it sags past a millimetre, if the plate is 8 mm. I wrote the numbers down.', at(19, '16:02'), [41, 48]),
  ] };
const NEWER = {
  id: 53, state: 'open', started_at: at(20, '10:10'), last_activity_at: at(20, '10:25'), turns: [
    turn(503, 'person', 'Draw the bracket with a curved rib, and check the drop at 45 kg.', at(20, '10:10')),
    turn(504, 'ashley', 'The curved rib gives you 14 mm more clearance. With the thicker plate, the estimated drop is now **0.72 mm** at 45 kg.', at(20, '10:16'), [42, 43, ...PIECES.filter((p) => [45, 46, 47, 49, 50].includes(p.id)).map((p) => p.id)]),
    turn(505, 'person', 'Good. I made the plate thicker, and I will print it tonight.', at(20, '10:25'), [44]),
    turn(506, 'ashley', 'That should hold. Tell me how the print comes out.', at(20, '10:26')),
  ] };

/** A tick or an added item, applied to checklist 48 as command 20. */
export function changeList(command: { type: string; item_id: number; done: boolean; text: string }): void {
  const list = PIECES.find((p) => p.id === 48)!;
  const { items } = JSON.parse(list.body) as { items: { id: number; text: string; done: boolean }[] };
  if (command.type === 'add_item') items.push({ id: items.length + 1, text: command.text, done: false });
  else items.find((i) => i.id === command.item_id)!.done = command.done;
  list.body = JSON.stringify({ items });
  list.changed_by = 20;
}

/** Every chat, as `/chat` pages them: `as` is `many` (two pages), `morefail` (the second fails), `none`, `down` or `long`
 * (a title, a last line and a title with no spaces too long for a row); anything else is one page of them all. */
export function everyChat(as: string | null, before: string | null): { status: number; body: unknown } {
  const all = [...PROJECT_CHATS, ...CHATS].sort((a, b) => b.last_active_at.localeCompare(a.last_active_at));
  const page = (chats: unknown[], next: string | null = null) => ({ status: 200, body: { chats, next } });
  if (as === 'down' || (as === 'morefail' && before !== null)) return { status: 503, body: { code: 'unavailable', detail: '' } };
  if (as === 'none') return page([]);
  if (as === 'long') {
    const title = 'Whether the curved rib or the thicker plate matters more for the drop, and what that means for the print '.repeat(2);
    return page([row(11, title, 22, 'ashley', `${title} ${title}`, 12), row(12, 'bracket_revision_final_'.repeat(6), 21, 'person', 'x'.repeat(200), 0), ...all]);
  }
  if (as !== 'many' && as !== 'morefail') return page(all);
  const many = Array.from({ length: 27 }, (_, i) => row(100 + i, `Chat number ${27 - i}`, 20, i % 2 ? 'person' : 'ashley', 'Tell me how the print comes out.', i % 3));
  return before === null ? page(many.slice(0, 20), 'p2') : page(many.slice(20));
}

/** The answer to a chats route, or null when the path is not one. */
export function chatsAnswer(path: string, method: string, search = ''): { status: number; body: unknown } | null {
  if (method === 'POST' && /^\/api\/benches\/\d+\/pieces\/\d+\/versions$/.test(path)) return { status: 200, body: { seq: 9, piece_id: 45 } };
  if (method === 'POST' && /^\/api\/chats\/\d+\/files$/.test(path)) return { status: 200, body: { seq: 10, piece_id: 46, bench_id: 31, turn_id: 507 } };
  if (method === 'POST' && /^\/api\/chats\/\d+\/links$/.test(path)) {
    PIECES.push(piece(47, 'site', 'example.org', 'https://example.org/shelf-guide', { changed_author: 'person', changed_person_id: 1 }));
    NEWER.turns.push(turn(508, 'person', 'example.org', at(20, '10:30'), [47]));
    return { status: 200, body: { seq: 11, piece_id: 47, bench_id: 31, turn_id: 508 } };
  }
  if (path === '/api/saved') {
    const bench = new URLSearchParams(search).get('bench_id');
    return { status: 200, body: { saved: SAVES.filter((s) => bench === null || s.bench_id === Number(bench)), next_before: null } };
  }
  if (path === '/api/chats' && new URLSearchParams(search).get('project') === '31') return { status: 200, body: { chats: CHATS.slice(0, 1), next: null } };
  if (path === '/api/chats' && new URLSearchParams(search).get('project') === '1') return { status: 200, body: { chats: PROJECT_CHATS, next: null } };
  if (path === '/api/chats' && /^\d+$/.test(new URLSearchParams(search).get('project') ?? '')) return { status: 200, body: { chats: [], next: null } };
  if (path === '/api/chats' && method === 'POST') return { status: 201, body: summary(7, 'New chat', 21) };
  if (path === '/api/chats') return { status: 200, body: { chats: CHATS, next: null } };
  const one = /^\/api\/chats\/(\d+)(\/conversations)?$/.exec(path);
  if (!one) return null;
  const id = Number(one[1]);
  if (one[2]) return { status: 200, body: { talks: id === 5 ? [NEWER, OLDER] : [], next: null } };
  if (method === 'DELETE') return { status: 204, body: null };
  const found = id === 6 ? summary(6, 'Nothing yet', 21) : [...CHATS, ...PROJECT_CHATS].find((c) => c.id === id);
  return found ? { status: 200, body: found } : { status: 404, body: { detail: 'not found' } };
}
