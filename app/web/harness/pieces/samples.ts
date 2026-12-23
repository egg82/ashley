// One piece or more of every kind, with invented bodies of the size people make, and each kind's empty, unreachable and
// ended states. `state` names the sample in the gallery.
import type { BenchPiece } from '../../src/api/types';
import { modelPiece } from '../fixtures';
import CIRCUITS from './circuits.json';

export interface Sample { state: string; piece: BenchPiece }

const at = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
let next = 1;

function piece(kind: string, title: string, body: unknown, more: Partial<BenchPiece> = {}): BenchPiece {
  const id = next++;
  return {
    id, kind, title, body: typeof body === 'string' ? body : JSON.stringify(body), piece_version: 1, version_number: 1, version_of: null, placement: { order: id },
    changed_by: id, changed_at: at(id * 9), changed_author: id % 4 ? 'ashley' : 'person', changed_person_id: id % 4 ? null : 1,
    last_run: null, simulations: [], automation: null, video: null, reader: null, pointer: null, line_pointer: null, region_pointer: null, part_pointer: null, file: null, site: null, recipe: null, wake: null, outside: false, ...more,
  } as BenchPiece;
}

const of = (state: string, ...args: Parameters<typeof piece>): Sample => ({ state, piece: piece(...args) });

const TYPES: Record<string, string> = { svg: 'image/svg+xml', md: 'text/markdown', csv: 'text/csv', pdf: 'application/pdf', wav: 'audio/wav', mp4: 'video/mp4', zip: 'application/zip' };

const BYTES: Record<string, number> = { 'shelf-wall.svg': 640, 'balcony-notes.md': 330, 'moisture.py': 330, 'readings.csv': 2700, 'packing.txt': 100, 'pump-log.txt': 83_999, 'pump.pdf': 640, 'bench-note.wav': 24_044 };

function file(state: string, kind: string, name: string, title: string, reachable = true): Sample {
  const media_type = TYPES[name.split('.').at(-1)!] ?? 'text/plain';
  const size_bytes = BYTES[name] ?? 48_200_000;
  return of(state, kind, title, '', { file: { name, media_type, size_bytes, image: media_type.startsWith('image/'), url: reachable ? `/files/${name}` : null, expires_at: null } });
}

const DOC = '## What it needs\n\nA 140 cm oak board weighs about **11.4 kg**. Three brackets spread that over the studs at 40.6 cm.\n\n1. Mark the studs\n2. Drill 4 mm pilots\n3. Fix the outer brackets first\n\n| part | count | from |\n|---|--:|---|\n| bracket | 3 | printed |\n| 5 × 60 mm screw | 9 | the drawer |\n\n> Keep 15 mm behind the board so the radiator can breathe.\n\nThe finish is hard wax oil: two thin coats, a day apart.\n\n### After\n\nCheck the screws once the heating has been on for a week. Oak moves.';
const PY = 'from statistics import median\n\nreadings = [2510, 2644, 2602, 2588, 2671]\n\ndef dry(values, line=2600):\n    """Whether the middle reading is past the line."""\n    return median(values) > line\n\nprint("dry" if dry(readings) else "fine")\n';
const CIRCUIT = 'mcu = Part("ESP32-C3", ref="U1")\npump = Part("Pump 5V", ref="M1")\nq = Part("AO3400", ref="Q1")\nr = Resistor("10k", ref="R1")\n\nnet("GATE", mcu.gpio4, q.g, r.a)\nnet("GND", mcu.gnd, q.s, r.b)\nnet("PUMP", q.d, pump.minus)\nnet("5V", mcu.v5, pump.plus)\n';
const AUTO = {
  alias: 'Water the balcony when it is dry', description: 'Not in the rain, and never at night.', mode: 'single',
  triggers: [{ trigger: 'state', entity_id: 'sensor.balcony_soil', to: 'dry', for: { minutes: 10 } }, { trigger: 'time', at: '07:30:00' }, { trigger: 'numeric_state', entity_id: 'sensor.balcony_moisture', below: 30 }, { trigger: 'sun', event: 'sunset', offset: '-00:20:00' }],
  conditions: [{ condition: 'state', entity_id: 'weather.home', state: 'sunny' }, { condition: 'time', after: '07:00:00', before: '21:00:00' }],
  actions: [{ action: 'switch.turn_on', target: { entity_id: 'switch.balcony_pump' } }, { delay: { seconds: 40 } }, { action: 'switch.turn_off', target: { entity_id: 'switch.balcony_pump' } }, { action: 'notify.send_message', data: { message: 'The balcony is watered.' } }, { choose: [{ conditions: [], sequence: [] }] }],
};
const SESSION = (n: number) => ({ source: 'herdr', session: `00000000-0000-4000-8000-00000000000${n}` });
const JOB = { job: 7, worker: 'agent', state: 'running', started: at(14), deadline: at(-46), finished: null, outputs: [], files_refused: 0, reason: null, machine: null, placed_by: 'sandbox', why: 'Only bench tools are needed', estimate_minutes: 5 };
const FACTS = { items: [
  { name: 'stud_spacing', value: 40.6, unit: 'cm', source: 'measured', tolerance: 0.2, ref: 'Stud finder, twice' }, { name: 'board_weight', value: 11.4, unit: 'kg', source: 'datasheet' },
  { name: 'wall_plaster', value: 12, unit: 'mm', source: 'guessed' }, { kind: 'choice', name: 'fixing', label: 'Fixing', value: 'Timber screw', source: 'stated' }, { name: 'rear_gap', value: 15, unit: 'mm', source: 'accepted' }] };
const RECIPE = { url: 'https://example.org/lentils', name: 'Red lentil soup', yield_text: '4 servings', makes: 4, serves: 2, factor: 0.5, prep_min: 10, cook_min: 25, total_min: 35,
  ingredients: [{ text: '200 g red lentils', shown: '100 g red lentils', scaled: true }, { text: '2 onions', shown: '1 onion', scaled: true }, { text: 'salt', shown: 'salt', scaled: false }], steps: ['Soften the onion in oil.', 'Add the lentils and 1 litre of water.', 'Simmer for 20 minutes, then salt.'] };
const PAGE = { url: 'https://example.org/oil', title: 'Hard wax oil, start to finish', recording: null, paragraphs: ['Sand to 150 and no finer, or the oil has nothing to hold.', 'Wipe on a thin coat and take off what has not soaked in after fifteen minutes.', 'Allow the oil to cure fully before anything heavy stands on it. That takes about a week in a warm room.', 'A second coat goes on after a day.'] };
const run = (run_outcome: string, exit_code: number | null, stdout: string, stderr = ''): BenchPiece['last_run'] => ({
  run_id: 5, piece_version: 1, started_at: at(4), finished_at: at(4),
  run_output: { run_outcome, exit_code, stdout, stderr, output_cut: false, files: { 'summary.txt': 'middle 2602' }, files_left_out: [], artifacts: [], report: null } } as unknown as BenchPiece['last_run']);
const INSTALLED = { install_proposal: null, last_install: { seq: 9, action: 'install', automation_id: 'automation.water_balcony', enabled: true, turn_off: null, started_at: at(60), install_ending: 'done', install_note: null, finished_at: at(60) }, shadow_run: null, unanswered_events: [] };
const PROPOSED = { ...INSTALLED, last_install: null, install_proposal: { seq: 4, piece_version: 1, enabled: true, turn_off: null, shadow: false } };

function model(state: string, drawn: boolean): Sample {
  const base = piece('model', 'Shelf bracket', 'plate = Box(215, 66, 8)\nrib = Wedge(60, 60, 8)\nshow(plate + rib)');
  const got = modelPiece(base.id, 1);
  const out = got.last_run!.run_output!;
  out.report!.checks = out.report!.checks.slice(0, 5);
  if (drawn) out.artifacts = [{ name: 'out/model.glb', size_bytes: 1200, media_type: 'model/gltf-binary', url: '/harness/model.glb', expires_at: null }, { name: 'out/model.stl', size_bytes: 9000, media_type: 'model/stl', url: '/harness/model.glb', expires_at: null }];
  return { state, piece: { ...base, last_run: drawn ? got.last_run : null } };
}

/** A circuit's run as the wire gave it: `circuits.json` is the API's own reading of the readouts captured from the circuit
 *  image (`app/tests/circuit_readouts/`). The drawing and the 3D model are stand-ins. */
function circuit(state: keyof typeof CIRCUITS, title: string): Sample {
  const got = CIRCUITS[state];
  const at_ = (name: string, media_type: string, url: string) => ({ name: `out/${got.name}${name}`, size_bytes: 9000, media_type, url: `${url}?${state}`, expires_at: null });
  const artifacts = [at_('.kicad_sch', 'text/plain', '/files/moisture.py'), at_('.svg', 'image/svg+xml', '/files/shelf-wall.svg'),
    ...(got.board?.unrouted == null ? [] : [at_('.kicad_pcb', 'text/plain', '/files/moisture.py'), at_('.glb', 'model/gltf-binary', '/harness/model.glb')]),
    ...(got.board && !got.board.stopped_by ? [at_('-fab.zip', 'application/zip', '/files/packing.txt'), at_('-pos.csv', 'text/csv', '/files/readings.csv')] : [])];
  const last = run('ran', 0, '') as unknown as { run_output: object };
  return of(state, 'circuit', title, CIRCUIT, { last_run: { ...last, run_output: { ...last.run_output, files: {}, artifacts, circuit: got } } as unknown as BenchPiece['last_run'] });
}

const DONE = [piece('document', 'Shelf plan', DOC), piece('code', 'Load check', PY)];

/** What the bench the samples are on also holds, as the pieces a job made. */
export const SAMPLES: Sample[] = [
  { state: 'full', piece: DONE[0]! }, of('empty', 'document', 'A plan to write', ''),
  of('full', 'note', 'Before you drill', 'The pipe runs left of the second stud. Stay 5 cm clear of it.\nAsk Ben for the long bit.'), of('empty', 'note', 'Blank note', ''),
  { state: 'ran', piece: { ...DONE[1]!, last_run: run('ran', 0, 'dry') } }, of('failed', 'code', 'Load check, second try', PY, { last_run: run('ran', 1, '', "NameError: name 'median' is not defined") }), of('empty', 'code', 'New script', ''),
  model('drawn', true), model('not run', false),
  of('full', 'circuit', 'Pump driver', CIRCUIT),
  circuit('passed', 'Divider'), circuit('errors', 'Crowded divider'), circuit('unrouted', 'Divider off its board'), circuit('lowered', 'Sensor board'), circuit('no_room', 'Divider with no room'), circuit('no_board', 'Sensor schematic'),
  of('installed', 'automation', 'Water when dry', AUTO, { automation: INSTALLED as BenchPiece['automation'] }), of('proposed', 'automation', 'Hall light at dusk', { alias: 'Hall light at dusk', triggers: [{ trigger: 'sun', event: 'sunset' }], actions: [{ action: 'light.turn_on', target: { entity_id: 'light.hall' } }] }, { automation: PROPOSED as BenchPiece['automation'] }), of('bare', 'automation', 'Unfinished', {}),
  of('full', 'wake', 'When the balcony is dry', { event: 'balcony_dry', brief: 'Say how long since it was watered, and offer to water it.', tools: ['house_state', 'house_act'] }, { wake: { senders: [{ bench_id: 1, piece_id: 4, title: 'Water when dry' }] } as BenchPiece['wake'] }),
  of('bars', 'chart', 'What the boards cost', JSON.stringify({ type: 'bar', x: { type: 'category', label: 'Board', unit: '' }, y: { label: 'Cost', unit: '£' },
    series: [{ name: 'Willow', points: [['Oak', 42], ['Birch', 31], ['Pine', 18]] }, { name: 'Ben', points: [['Oak', 48], ['Birch', null], ['Pine', 20]] }] })),
  of('part done', 'checklist', 'Shelf shopping', { items: [
    { id: 1, text: 'Borrow the long level', done: false }, { id: 2, text: 'Steel brackets', done: true, group: 'From the shop', how_much: '2' },
    { id: 3, text: 'Hardwax oil', done: false, group: 'From the shop', how_much: '750 ml' }] }), of('empty', 'checklist', 'Nothing on it', ''),
  of('full', 'diagram', 'How the water gets there', 'flowchart LR\n  S[Soil sensor] --> A{Dry?}\n  A -->|yes| P[Pump, 40 s]\n  A -->|no| W[Wait 10 min]\n  P --> W'), of('broken', 'diagram', 'A diagram with a slip', 'flowchart LR\n  A[one --> B'),
  of('full', 'facts', 'The wall', FACTS), of('none', 'facts', 'The other wall', { items: [] }),
  of('framed', 'site', 'Bracket guide', 'https://example.org/shelf', { site: { frameable: null, title: '' } as BenchPiece['site'] }), of('refuses', 'site', 'Oak finish guide', 'https://example.org/oil', { site: { frameable: false, title: 'Hard wax oil, start to finish' } as BenchPiece['site'] }),
  of('full', 'video', 'Fixing to studs', '{}', { video: { provider: 'file', url: 'https://example.org/a.mp4', embed_url: 'https://example.org/a.mp4', start: 0 } as BenchPiece['video'] }),
  of('live', 'session', 'The firmware session', SESSION(1)), of('unreachable', 'session', 'The other machine', SESSION(2)), of('ended', 'session', 'Yesterday’s session', SESSION(3)),
  of('full', 'reader', 'Hard wax oil', 'page', { reader: PAGE, pointer: { seq: 3, paragraph: 2, start: 0, end: 28 } as BenchPiece['pointer'] }), of('empty', 'reader', 'A page to read', 'x'),
  of('full', 'recipe', 'Lentil soup for two', '{}', { recipe: RECIPE as unknown as BenchPiece['recipe'] }),
  file('full', 'image', 'shelf-wall.svg', 'The wall now'), file('unreachable', 'image', 'shelf-wall.svg', 'The wall before', false),
  file('markdown', 'file', 'balcony-notes.md', 'Balcony notes'), file('code', 'file', 'moisture.py', 'Sensor script'), file('table', 'file', 'readings.csv', 'Soil readings'), file('text', 'file', 'packing.txt', 'Packing'), file('long', 'file', 'pump-log.txt', 'Pump log'),
  file('pdf', 'file', 'pump.pdf', 'Pump datasheet'), file('other', 'file', 'bracket.zip', 'Bracket files'), file('unreachable', 'file', 'readings.csv', 'Last year’s readings', false),
  file('full', 'clip', 'drill.mp4', 'Drilling the pilot'), file('full', 'audio', 'bench-note.wav', 'Note from the bench'), file('unreachable', 'audio', 'bench-note.wav', 'Lost recording', false),
  of('running', 'job', 'Rendering the bracket', JOB), of('done', 'job', 'Shelf research', { ...JOB, state: 'done', finished: at(2), outputs: [...DONE.map((p) => p.id), 99_999], files_refused: 1 }), of('failed', 'job', 'Print estimate', { ...JOB, worker: 'claude_code', state: 'timed_out', finished: at(2), machine: 'workstation', placed_by: 'fit_busy_unknown', why: 'The slicer and the printer profiles are only on that machine, and the run is too long for the sandbox', estimate_minutes: null }),
  ...([['working', 11, 'running'], ['waiting', 12, 'blocked'], ['unreachable', 13, 'running'], ['gone', 14, 'running'], ['long', 15, 'running']] as const)
    .map(([name, job, state]) => of(`session-${name}`, 'job', `Flash the pump (${name})`, { ...JOB, job, state, worker: 'claude_code', machine: 'workstation', placed_by: 'named' })),
  of('session-ended', 'job', 'Flash the pump (ended)', { ...JOB, job: 16, state: 'done', finished: at(2), worker: 'claude_code', machine: 'workstation', placed_by: 'named' }),
  of('unlisted', 'hologram', 'From a newer Ashley', 'A body this page has no kind for.'),
];
