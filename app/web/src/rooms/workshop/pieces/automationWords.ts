// A Home Assistant automation's config said in sentences, for the person approving it. A line's words name an entity by its
// id's own words and carry the id beside them. Nothing in an item is dropped: a key no sentence covers is said after it
// as "key value".

export type Line = { says: string; ids: string[]; sub?: Line[] };
export type Automation = { triggers: Line[]; conditions: Line[]; actions: Line[] };

type Item = Record<string, unknown>;

/** A JSON object, not a list. */
function isItem(value: unknown): value is Item {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}

/** A list, or the one thing HA lets stand where a list may. */
function list(value: unknown): unknown[] {
  if (value === undefined || value === null || value === '') return [];
  return Array.isArray(value) ? value : [value];
}

const spaced = (s: string) => s.replace(/_/g, ' ');
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function plain(value: unknown): string {
  if (Array.isArray(value)) return value.map(plain).join(', ');
  if (isItem(value)) return Object.entries(value).map(([k, v]) => `${spaced(k)} ${plain(v)}`).join(', ');
  return String(value);
}

const either = (value: unknown) => list(value).map(plain).join(' or ');

const UNITS = ['days', 'hours', 'minutes', 'seconds', 'milliseconds'];

const count = (n: number, unit: string) => `${n} ${n === 1 ? unit.slice(0, -1) : unit}`;

/** A length of time as HA writes one (`"00:00:40"`, seconds, or `{minutes: 10}`), without its sign. */
function span(value: unknown): string {
  if (typeof value === 'number') return count(Math.abs(value), 'seconds');
  const clock = typeof value === 'string' ? /^-?(\d+):(\d\d)(?::(\d\d))?$/.exec(value) : null;
  const parts: Item | null = clock ? { hours: Number(clock[1]), minutes: Number(clock[2]), seconds: Number(clock[3] ?? 0) } : isItem(value) ? value : null;
  if (!parts || Object.keys(parts).some((k) => !UNITS.includes(k))) return plain(value);
  const said = UNITS.filter((k) => Number(parts[k]) !== 0 && parts[k] !== undefined).map((k) => (Number.isFinite(Number(parts[k])) ? count(Number(parts[k]), k) : `${plain(parts[k])} ${k}`));
  return said.join(' ') || '0 seconds';
}

const ENTITY = /^[a-z_]+\.[a-z0-9_]+$/;

/** One item being read: what a sentence takes from it, the ids it names, and what is left over. */
class Reading {
  readonly ids: string[] = [];
  private readonly left: Map<string, unknown>;

  constructor(item: Item) {
    this.left = new Map(Object.entries(item));
  }

  has(key: string): boolean {
    return this.left.get(key) !== undefined && this.left.get(key) !== null;
  }

  take(key: string): unknown {
    const value = this.left.get(key);
    this.left.delete(key);
    return value;
  }

  /** `value` in words: an entity id by its own words, the id kept; anything else as it is. */
  name(value: unknown, joiner = 'and'): string {
    return list(value).map((v) => {
      if (typeof v !== 'string' || !ENTITY.test(v)) return plain(v).replace(/^(\d\d:\d\d):00$/, '$1');
      this.ids.push(v);
      return spaced(v.slice(v.indexOf('.') + 1));
    }).join(` ${joiner} `);
  }

  /** What an action is aimed at, `entity_id` and `target`; `entities` when every target is an entity's id. */
  target(): { at: string; entities: boolean } {
    const at = this.take('target');
    const said: string[] = [];
    const named = [...list(this.left.get('entity_id')), ...(isItem(at) ? Object.values(at).flatMap(list) : list(at))];
    if (this.has('entity_id')) said.push(this.name(this.take('entity_id')));
    for (const [key, value] of Object.entries(isItem(at) ? at : {})) {
      said.push(key === 'entity_id' ? this.name(value) : `${spaced(key.replace(/_id$/, ''))} ${this.name(value)}`);
    }
    if (at !== undefined && !isItem(at)) said.push(plain(at));
    return { at: said.join(' and '), entities: named.length > 0 && named.every((v) => typeof v === 'string' && ENTITY.test(v)) };
  }

  line(says: string, sub?: Line[]): Line {
    const alias = this.take('alias');
    const off = this.left.get('enabled') === false;
    if (typeof this.left.get('enabled') === 'boolean') this.left.delete('enabled');
    const rest = [...this.left].map(([k, v]) => `${spaced(k)} ${plain(v)}`).join(', ');
    const full = `${capital(says)}${rest ? `, ${rest}` : ''}${alias ? `, named “${plain(alias)}”` : ''}${off ? ' (turned off)' : ''}`;
    return { says: full, ids: this.ids, ...(sub ? { sub } : {}) };
  }
}

const held = (r: Reading) => (r.has('for') ? ` for ${span(r.take('for'))}` : '');

function sunAt(event: string, offset: unknown): string {
  if (offset === undefined || offset === null || offset === 0) return event;
  const before = String(offset).startsWith('-');
  return `${span(offset)} ${before ? 'before' : 'after'} ${event}`;
}

function bounds(r: Reading): string {
  const above = r.has('above') ? `above ${r.name(r.take('above'))}` : '';
  const below = r.has('below') ? `below ${r.name(r.take('below'))}` : '';
  return [above, below].filter(Boolean).join(' and ');
}

/** The entity a state or number is read from, with its attribute when one is named. */
function subject(r: Reading, joiner: string): string {
  const name = r.name(r.take('entity_id'), joiner);
  return r.has('attribute') ? `${name}’s ${spaced(plain(r.take('attribute')))}` : name;
}

const TRIGGERS: Record<string, (r: Reading) => string> = {
  state: (r) => {
    const who = subject(r, 'or');
    const from = r.has('from') ? either(r.take('from')) : null;
    const to = r.has('to') ? either(r.take('to')) : null;
    const moved = from !== null && to !== null ? `goes from ${from} to ${to}` : to !== null ? `turns ${to}` : from !== null ? `stops being ${from}` : 'changes';
    return `${who} ${moved}${r.has('for') ? ` and stays so${held(r)}` : ''}`;
  },
  numeric_state: (r) => { const who = subject(r, 'or'); return `${who} goes ${bounds(r)}${held(r)}`; },
  time: (r) => `at ${r.name(r.take('at'), 'or')}`,
  time_pattern: () => 'on a time pattern',
  sun: (r) => `at ${sunAt(plain(r.take('event')), r.take('offset'))}`,
  event: (r) => `the event ${either(r.take('event_type'))} happens`,
  template: (r) => `this template becomes true: ${plain(r.take('value_template'))}${held(r)}`,
  homeassistant: (r) => `Home Assistant ${r.take('event') === 'shutdown' ? 'shuts down' : 'starts'}`,
  zone: (r) => `${r.name(r.take('entity_id'), 'or')} ${r.take('event') === 'leave' ? 'leaves' : 'enters'} ${r.name(r.take('zone'))}`,
};

function trigger(item: unknown): Line {
  if (!isItem(item)) return { says: capital(plain(item)), ids: [] };
  const r = new Reading(item);
  const kind = r.has('trigger') ? r.take('trigger') : r.take('platform');
  const known = TRIGGERS[String(kind)];
  return r.line(known ? known(r) : kind === undefined ? 'a trigger' : `a ${spaced(String(kind))} trigger`);
}

const GROUPS: Record<string, string> = { and: 'all of these', or: 'any of these', not: 'none of these' };

const CONDITIONS: Record<string, (r: Reading) => string> = {
  state: (r) => { const who = subject(r, 'and'); return `${who} is ${either(r.take('state'))}${held(r)}`; },
  numeric_state: (r) => { const who = subject(r, 'and'); return `${who} is ${bounds(r)}`; },
  time: (r) => {
    const after = r.has('after') ? r.name(r.take('after')) : null;
    const before = r.has('before') ? r.name(r.take('before')) : null;
    const days = r.has('weekday') ? ` on ${list(r.take('weekday')).map(plain).join(', ')}` : '';
    const when = after !== null && before !== null ? ` between ${after} and ${before}` : after !== null ? ` after ${after}` : before !== null ? ` before ${before}` : '';
    return `it is${when}${days}`;
  },
  sun: (r) => {
    const said = ['after', 'before'].flatMap((side) => (r.has(side) ? [`${side} ${sunAt(plain(r.take(side)), r.take(`${side}_offset`))}`] : []));
    return `it is ${said.join(' and ')}`;
  },
  zone: (r) => `${r.name(r.take('entity_id'))} is in ${r.name(r.take('zone'), 'or')}`,
  template: (r) => `this template is true: ${plain(r.take('value_template'))}`,
};

function condition(item: unknown): Line {
  if (!isItem(item)) return { says: `This template is true: ${plain(item)}`, ids: [] };
  const r = new Reading(item);
  const short = Object.keys(GROUPS).find((k) => r.has(k));
  if (short) return r.line(GROUPS[short]!, list(r.take(short)).map(condition));
  const kind = String(r.take('condition'));
  if (GROUPS[kind]) return r.line(GROUPS[kind], list(r.take('conditions')).map(condition));
  const known = CONDITIONS[kind];
  return r.line(known ? known(r) : `a ${spaced(kind)} condition`);
}

const VERBS: Record<string, string> = { turn_on: 'turn on', turn_off: 'turn off', toggle: 'toggle' };

function service(r: Reading, called: string): string {
  const [domain = '', verb = ''] = called.split('.', 2);
  const { at, entities } = r.target();
  const given = r.take('data');
  const data = isItem(given) ? { ...given } : null;
  const message = data?.message;
  if (data) delete data.message;
  const extra = data ? plain(data) : given === undefined ? '' : plain(given);
  const to = at ? ` ${at}` : '';
  const does = domain === 'notify' ? `send a ${verb === 'send_message' ? 'notification' : `${spaced(verb)} notification`}${to ? ` to${to}` : ''}`
    : VERBS[verb] && entities ? `${VERBS[verb]}${to}`
    : `${spaced(domain)}: ${spaced(verb)}${to}`;
  return `${does}${message === undefined ? '' : `: “${plain(message)}”`}${extra ? `, with ${extra}` : ''}`;
}

/** One `choose` option: its conditions, then what it does; a condition that holds others gets lines of its own. */
function option(item: unknown): Line {
  const r = new Reading(isItem(item) ? item : {});
  const when = list(r.take('conditions')).map(condition);
  const then = list(r.take('sequence')).map(action);
  if (when.some((l) => l.sub)) return r.line('when', [...when, { says: 'Then', ids: [], sub: then }]);
  const ids = when.flatMap((l) => l.ids);
  const said = when.map((l) => l.says.charAt(0).toLowerCase() + l.says.slice(1)).join(' and ');
  const line = r.line(said ? `when ${said}` : 'with no condition', then);
  return { ...line, ids: [...ids, ...line.ids] };
}

function chooses(r: Reading): Line {
  const options = list(r.take('choose')).map(option);
  const other = list(r.take('default')).map(action);
  return r.line('choose one', other.length ? [...options, { says: 'Otherwise', ids: [], sub: other }] : options);
}

function branches(r: Reading): Line {
  const tests = list(r.take('if')).map(condition);
  const then: Line = { says: 'Then', ids: [], sub: list(r.take('then')).map(action) };
  const other = list(r.take('else')).map(action);
  return r.line('if', [...tests, then, ...(other.length ? [{ says: 'Otherwise', ids: [], sub: other }] : [])]);
}

function repeats(r: Reading): Line {
  const how = r.take('repeat');
  const inner = new Reading(isItem(how) ? how : {});
  const sub = list(inner.take('sequence')).map(action);
  for (const [key, word] of [['while', 'While'], ['until', 'Until']] as const) {
    if (inner.has(key)) sub.push({ says: word, ids: [], sub: list(inner.take(key)).map(condition) });
  }
  const times = inner.has('count') ? ` ${plain(inner.take('count'))} times` : inner.has('for_each') ? ` for each of ${plain(inner.take('for_each'))}` : '';
  return r.line(inner.line(`repeat${times}`).says, sub);
}

const STEPS: [string, (r: Reading) => Line][] = [
  ['delay', (r) => r.line(`wait ${span(r.take('delay'))}`)],
  ['wait_template', (r) => r.line(`wait until this template is true: ${plain(r.take('wait_template'))}`)],
  ['wait_for_trigger', (r) => { const sub = list(r.take('wait_for_trigger')).map(trigger); return r.line('wait for', sub); }],
  ['choose', chooses],
  ['if', branches],
  ['repeat', repeats],
  ['parallel', (r) => { const sub = list(r.take('parallel')).map(action); return r.line('at the same time', sub); }],
  ['sequence', (r) => { const sub = list(r.take('sequence')).map(action); return r.line('in order', sub); }],
  ['scene', (r) => r.line(`turn on the scene ${r.name(r.take('scene'))}`)],
  ['stop', (r) => r.line(`stop: ${plain(r.take('stop'))}`)],
  ['event', (r) => r.line(`send the event ${plain(r.take('event'))}`)],
];

function action(item: unknown): Line {
  if (!isItem(item)) return { says: capital(plain(item)), ids: [] };
  const r = new Reading(item);
  const called = r.has('action') ? 'action' : r.has('service') ? 'service' : null;
  if (called) return r.line(service(r, String(r.take(called))));
  if (r.has('condition') || Object.keys(GROUPS).some((k) => r.has(k))) {
    const test = condition(item);
    return { ...test, says: `Carry on only if: ${test.says.charAt(0).toLowerCase()}${test.says.slice(1)}` };
  }
  const step = STEPS.find(([key]) => r.has(key));
  return step ? step[1](r) : r.line('a step');
}

/** A config's three parts in words, under either of HA's spellings (`triggers` or `trigger`). */
export function automationWords(config: Item): Automation {
  return {
    triggers: list(config.triggers ?? config.trigger).map(trigger),
    conditions: list(config.conditions ?? config.condition).map(condition),
    actions: list(config.actions ?? config.action).map(action),
  };
}

/** An automation body's config; null when it is not a JSON object. */
export function parsedConfig(body: string): Item | null {
  try {
    const got: unknown = JSON.parse(body);
    return isItem(got) ? got : null;
  } catch {
    return null;
  }
}

/** An automation in one line, what sets it off; null when its body names no trigger. */
export function triggerLine(body: string): string | null {
  const config = parsedConfig(body);
  const [first, ...more] = config ? automationWords(config).triggers : [];
  if (!first) return null;
  return more.length ? `${first.says}, or ${more.length} more` : first.says;
}
