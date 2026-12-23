// Made-up data for the Desk harness: a board with every lane and action, a short conversation, the house. The names are
// a fixture household's, nobody's real ones; the longest titles are long on purpose.
import type { BroughtUp, ErrandCard, HouseAttention, HouseGlance, HousePrinter, KioskControl, WorkItem } from '../../src/api/types';

const at = (h: number, m = 0) => new Date(Date.UTC(2026, 10, 27, h, m)).toISOString();
const OPEN = 31;

export const CONVERSATION_ID = OPEN;

export const WORK: WorkItem[] = [
  { kind: 'proposal', id: 11, title: 'Turn the heating down 2° tomorrow, 9 to 5, while everyone is out', state: 'waiting_on_you', lane: 'waiting', at: at(9, 58), conversation_id: OPEN, repeats: false, can_tap: true, can_undo: false },
  { kind: 'proposal', id: 12, title: 'Delete the automation "Porch light at dusk"', state: 'waiting_on_you', lane: 'waiting', at: at(9, 40), conversation_id: OPEN, repeats: false, can_tap: false, can_undo: false },
  { kind: 'proposal', id: 13, title: 'Which pharmacy for the refill?', state: 'waiting_on_you', lane: 'waiting', at: at(8, 10), conversation_id: 7, repeats: false, can_tap: false, can_undo: false },
  { kind: 'watch', id: 40, title: 'Watching for the pump to ship', state: 'running', lane: 'doing', at: at(7), repeats: false, can_tap: false, can_undo: false },
  { kind: 'open_errand', id: 41, title: 'Finding a cheaper internet plan', state: 'running', lane: 'doing', at: at(10, 2), until_local: '2026-11-28T17:00', repeats: false, can_tap: false, can_undo: false, errand_id: 38 },
  { kind: 'watch', id: 42, title: 'Watching the build of the sensor firmware until it passes', state: 'stopped', lane: 'doing', at: at(6, 30), repeats: false, can_tap: false, can_undo: false },
  { kind: 'watch', id: 43, title: 'Watching the oven temperature while the bread proves', state: 'on_hold', lane: 'doing', at: at(5, 15), repeats: false, can_tap: false, can_undo: false },
  { kind: 'bench', id: 5, title: 'Balcony watering', state: 'open', lane: 'doing', at: at(10, 2), repeats: false, can_tap: false, can_undo: false },
  { kind: 'action', id: 71, title: 'Turned on the porch light', state: 'done', lane: 'on_her_own', at: at(17, 48), cause: { kind: 'watch', id: 40 }, undo: null, repeats: false, can_tap: false, can_undo: false },
  { kind: 'action', id: 72, title: 'Put 4 mm pump tubing (2 m) on the Hardware list', state: 'done', lane: 'on_her_own', at: at(7, 58), cause: { kind: 'bench', id: 5 }, undo: { kind: 'todo_remove', ref: '4 mm pump tubing', within: 'todo.hardware' }, repeats: false, can_tap: false, can_undo: true },
  { kind: 'action', id: 73, title: 'Added an automation: "Close the garage at 22:00 when nobody is in the garage and the door has been open for more than ten minutes"', state: 'done', lane: 'on_her_own', at: at(9, 12), cause: { kind: 'wake', id: 900 }, undo: { kind: 'house_delete', ref: 'automation.garage_close', within: 'automation' }, repeats: false, can_tap: false, can_undo: true },
  { kind: 'action', id: 74, title: 'Labelled 3 mails from the school', state: 'done', lane: 'on_her_own', at: at(8, 2), cause: { kind: 'turn', id: 3 }, undo: { kind: 'reminder_cancel', ref: '9', within: null }, repeats: false, can_tap: false, can_undo: false, undone: { at: at(8, 30), how: 'undone' } },
  { kind: 'errand', id: 81, title: 'Firmware rerun: dry now reads 412', state: 'done', lane: 'done_untold', at: at(10, 2), repeats: false, can_tap: false, can_undo: false },
  { kind: 'errand', id: 91, title: 'Not worth raising: the bins went out a day early', state: 'done', lane: 'kept_quiet' as WorkItem['lane'], at: at(6), repeats: false, can_tap: false, can_undo: false },
];

const ATTENTION: Record<string, HouseAttention> = {
  needs: { waiting_on_you: 3, printer_faults: null, house_unreadable: false, fixes: [
    { entity_id: 'lock.back_door', name: 'Back door', problem: 'unlocked', action: 'lock.lock' },
    { entity_id: 'cover.garage', name: 'Garage', problem: 'open', action: 'cover.close_cover' },
  ] },
  zero: { waiting_on_you: 0, printer_faults: 0, house_unreadable: false, fixes: [] },
  unknown: { waiting_on_you: null, printer_faults: null, house_unreadable: null, fixes: null },
};

export function glanceOf(kind: string): HouseGlance {
  return {
    home: kind === 'unknown' ? null : ['Maya', 'Theo', 'Jonah'],
    away: kind === 'unknown' ? null : [{ name: 'Iris', place: 'School' }, { name: 'Sam', place: null }],
    needs_attention: ATTENTION[kind] ?? ATTENTION.needs!,
    weather_connected: false,
    weather: null,
    calendar_connected: true,
    calendar: [
      { title: 'Iris, climbing', day: 'today', time: '18:30', until_time: null },
      { title: 'Bins out', day: 'today', time: null, until_time: null },
      { title: 'Iris, dentist', day: 'tomorrow', time: '15:30', until_time: null },
    ],
  };
}

export const CONTROLS: KioskControl[] = [
  { name: 'living-lights', label: 'Living room', on: true },
  { name: 'porch-light', label: 'Porch', on: false },
  { name: 'kitchen-lights', label: 'Kitchen', on: null },
  { name: 'movie-night', label: 'Movie night', on: null },
  { name: 'all-off', label: 'Everything off', on: null },
  { name: 'bedroom-lights', label: 'Bedroom', on: false },
  { name: 'hall-lights', label: 'Hall', on: true },
  { name: 'garden-lights', label: 'Garden', on: false },
];

export const PRINTERS: HousePrinter[] = [
  { printer_id: '1', name: 'Shed P1S', printer_model: 'P1S', online: true, state: 'RUNNING', print_name: 'Planter base v3, 0.2 mm, PETG',
    percent: 63.4, minutes_left: 97, layer: 212, layers: 340, problems: [] },
  { printer_id: '2', name: 'Attic X1C', printer_model: 'X1C', online: true, state: 'PAUSE', print_name: 'Cable clips ×24',
    percent: 18, minutes_left: 41, layer: 9, layers: 52, problems: ['AMS slot 3 is out of filament'] },
];

export function turn(id: number, author: 'person' | 'ashley', text: string, minute: number, brought: BroughtUp[] = []) {
  return { id, author, text, at: at(9, minute), follows: false, continued_on: null, attachment: null, runs: [], looks: [], working: false, agree: null, voiced: false, receipts: null, agreed: null, piece_ids: [], brought_up: brought, answer_choices: [], unmeasured_figures: [] as string[] };
}

export const CONVERSATION = {
  thread: 'person:1:web',
  conversation_id: OPEN,
  started_at: at(9, 50),
  turns: [
    turn(1, 'person', 'Did the sensor thing ever get sorted?', 50),
    turn(2, 'ashley', 'Yes. It read 1023 when dry because the sensor pin had no pull-down. I added one to the wiring and reran: dry now reads 412.', 51),
    turn(3, 'person', 'Is it going to rain Saturday?', 55),
    turn(4, 'ashley', "Dry until about 4. Everyone's out 9 to 5 tomorrow, so I'd like to turn the heating down 2° while the house is empty.", 58),
    turn(5, 'person', 'How long on the planter?', 59),
    turn(6, 'ashley', 'About an hour and a half: the shed printer is at layer 212 of 340.', 59, [{ kind: 'printer', ref: '1' }, { kind: 'person', ref: '1' }]),
    turn(7, 'person', 'And the clips upstairs?', 60),
    turn(8, 'ashley', 'Paused. Slot 3 ran out of filament, so it needs a new spool before it can go on.', 60, [{ kind: 'printer', ref: '2' }, { kind: 'printer', ref: '9' }, { kind: 'person', ref: '1' }, { kind: 'person', ref: '2' }]),
    turn(9, 'person', "Can you see if there's a cheaper internet plan than ours? Same speed or better, and no contract longer than a year.", 61),
    turn(10, 'ashley', "On it. I'll read the providers' plans over the day and tell you what I find by tomorrow evening.", 61, [{ kind: 'errand', ref: 'open_errand:38' }]),
  ],
};

/** A line after her last, so what that line brought up folds to its chip. */
export const LATER = turn(11, 'person', 'Thanks. And is the bread done?', 62);

/** A line of hers after her last that asks with choices, drawn as buttons while it is the latest. */
export const ASKING = { ...turn(11, 'ashley', 'The fibre co-op can install on Tuesday at 4:30 or Thursday at 9:00. Which suits you?', 62),
  answer_choices: ['Tuesday 4:30', 'Thursday 9:00', 'Neither'], unmeasured_figures: [] };

/** What check 40's answer asked, while it is the newest thing said to the person. */
export const QUESTION = { text: 'The fibre co-op can install on Tuesday at 4:30 or Thursday at 9:00. Which suits you?',
  answer_choices: ['Tuesday 4:30', 'Thursday 9:00', 'Neither'], unmeasured_figures: [] };

const soon = new Date(Date.now() + 3 * 3600_000).toISOString();

/** The cards the board's errand rows open, by ref: an open-ended errand over several checks, a one-shot one done and not
 * yet told, and one whose asking words were not kept. */
export const ERRANDS: Record<string, ErrandCard> = {
  'open_errand:38': {
    kind: 'open_errand', id: 38, asked_words: "Can you see if there's a cheaper internet plan than ours? Same speed or better, and no contract longer than a year.",
    understood: 'Find a cheaper internet plan at the same speed or better, contract a year at most', until_local: '2026-11-28T17:00',
    earlier_pruned: false, errand_steps: [],
    assumed: [
      { said: 'cheaper', taken_as: 'under $65 a month, what you pay now' },
      { said: 'same speed or better', taken_as: '500 Mbps down or more' },
    ],
    errand_checks: [
      { id: 38, at: at(6), notes: null, judged_quiet: true, told: false, errand_steps: [], brought_up: [] },
      { id: 39, at: at(7), notes: null, judged_quiet: true, told: false, errand_steps: [], brought_up: [] },
      { id: 40, at: at(8), notes: 'Two left to read: the fibre co-op and the cable company. Ask about the install fee.', judged_quiet: false, told: true,
        errand_steps: [
          { id: 75, summary: 'Put "Compare internet plans" on the Household to-do list', at: at(8, 2), can_undo: true },
          { id: 76, summary: 'Saved the four plans read so far to a note called "Internet plans, November"', at: at(8, 3), can_undo: false },
          { id: 77, summary: 'Set a reminder for Friday: "Current internet contract ends in 30 days"', at: at(8, 4), can_undo: false, undone: { at: at(9), how: 'undone' } },
        ],
        brought_up: [{ kind: 'web', ref: 'https://example.org/plans/fibre-500' }] },
      { id: 41, at: soon, notes: null, judged_quiet: false, told: false, errand_steps: [], brought_up: [] },
    ],
    for_you: [
      { id: 14, summary: 'Send the cable company the contact form asking for their retention offer', conversation_id: OPEN, can_tap: true },
      { id: 15, summary: 'Which matters more, the lower price or no install fee?', conversation_id: 7, can_tap: false },
    ],
  },
  'errand:81': { kind: 'errand', id: 81, asked_words: 'Rerun the moisture sensor test once the pull-down is in and tell me what dry reads.', state: 'done',
    errand_checks: [], earlier_pruned: false, for_you: [], told_at: null, assumed: [], errand_steps: [
      { id: 78, summary: 'Reran "Moisture sensor test" on the Balcony watering bench', at: at(10), can_undo: false },
      { id: 79, summary: 'Put "Recalibrate the dry reading" on the Hardware to-do list', at: at(10, 1), can_undo: true },
    ] },
  'errand:91': { kind: 'errand', id: 91, asked_words: null, state: 'done', errand_checks: [], earlier_pruned: false, for_you: [], told_at: at(6, 5), errand_steps: [], assumed: [] },
};
