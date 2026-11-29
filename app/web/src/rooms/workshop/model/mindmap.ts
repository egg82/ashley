// A bench drawn as a mindmap: positions from the links between pieces, the goal at the origin. Pure, no DOM, no
// randomness. Positions are TOP-LEFT corners, in bench units (px), and `pin` is a top-left corner too.
//
// Placement is a single greedy pass over a growing set of obstacles: the goal, then pinned pieces (exactly where
// pinned), then pieces kept where they were, then the rest parents-first. A piece is kept when it has a previous
// position whose links are the ones it is placed under now, and that spot is clear (else it goes to the nearest clear
// slot); a piece whose links changed is placed again by them. Parents-first is a topological order over the links (a
// link's `to` is the parent), ids breaking ties and a cycle broken at its lowest id, so a link counts whichever piece
// is older. Each piece goes to the cheapest clear slot searched outward from the piece it links to first, pulled toward
// all it links to (from the goal, by golden angle of its order, when it has none). A pin placed up front is ignored
// while choosing the slot of a piece placed before it, unless the slot would touch it, so a pin does not change where
// earlier pieces went.
//
// Consequences. A piece whose links did not change never moves for another's sake: adding or removing a piece, or a
// link elsewhere, displaces nothing; a link added or removed places that piece again by its links, so the open page
// draws what a reload draws. A layout with `previous = null` reproduces the one grown piece by piece when links point
// at older pieces. The two can still differ after: a removal (the gap stays in the grown one, is filled in the fresh
// one), a resize, a pin dropped on a piece (that piece moves), a reorder (the order ranks pieces that link to
// nothing), and a piece placed again by a link (it takes the nearest clear slot among pieces that stayed).
export type LinkKind = 'part_of' | 'depends_on' | 'version_of';

export interface MapPiece {
  id: number;
  /** Reading order. */
  order: number;
  /** Measured content size, or the person's box. */
  size: { w: number; h: number };
  pin: Pt | null;
}
export interface MapLink {
  from: number;
  kind: LinkKind;
  to: number;
}
export interface Pt {
  x: number;
  y: number;
}
export interface Box extends Pt {
  w: number;
  h: number;
}
/** A box and the links its piece was placed under (`under`), so the next pass can tell a piece whose links changed. */
export interface Placed extends Pt {
  under: string;
}
export interface Laid extends Box, Placed {}
export interface MindmapInput {
  pieces: readonly MapPiece[];
  links: readonly MapLink[];
  /** The last pass's positions and the links each piece was placed under, by piece id. */
  previous: ReadonlyMap<number, Placed> | null;
  goal: { w: number; h: number };
}

/** The clear space kept between any two boxes. */
export const GAP = 24;
const STEP = 24;
const ANGLES = 36;
const MAX_RINGS = 400;
const EXTRA_RINGS = 2;
const GOLDEN = 2.399963229728653;
const TURN_ROOT = 300;
const TURN_CHILD = 80;
// A piece lands beside a version first, then under a parent, then near what it depends on.
const KIND_RANK: Record<LinkKind, number> = { version_of: 0, part_of: 1, depends_on: 2 };

interface Want {
  at: Pt;
  pull: Pt[];
  facing: number | null;
  turn: number;
}

const centre = (b: Box): Pt => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });
const dist = (a: Pt, b: Pt): number => Math.hypot(a.x - b.x, a.y - b.y);

function angleBetween(a: number, b: number): number {
  const d = (((a - b) % (2 * Math.PI)) + 3 * Math.PI) % (2 * Math.PI);
  return Math.abs(d - Math.PI);
}

function clear(b: Box, placed: readonly Box[]): boolean {
  for (const o of placed) {
    if (b.x < o.x + o.w + GAP && o.x < b.x + b.w + GAP && b.y < o.y + o.h + GAP && o.y < b.y + b.h + GAP) return false;
  }
  return true;
}

function costOf(c: Pt, want: Want): number {
  let cost = 0;
  for (const p of want.pull) cost += dist(c, p);
  if (want.facing !== null) {
    cost += (want.turn * angleBetween(Math.atan2(c.y - want.at.y, c.x - want.at.x), want.facing)) / Math.PI;
  }
  return cost;
}

/** The cheapest clear top-left for a box of `size`, on rings searched outward from `want.at`. */
function slotFor(size: { w: number; h: number }, want: Want, placed: readonly Box[]): Pt {
  let best: Pt | null = null;
  let bestCost = Infinity;
  let rings = EXTRA_RINGS + 1;
  for (let k = 1; k <= MAX_RINGS && rings > 0; k++) {
    let found = false;
    for (let a = 0; a < ANGLES; a++) {
      const t = (a * 2 * Math.PI) / ANGLES;
      const c = { x: want.at.x + STEP * k * Math.cos(t), y: want.at.y + STEP * k * Math.sin(t) };
      const box = { x: c.x - size.w / 2, y: c.y - size.h / 2, w: size.w, h: size.h };
      if (!clear(box, placed)) continue;
      found = true;
      const cost = costOf(c, want);
      if (cost < bestCost) {
        bestCost = cost;
        best = { x: box.x, y: box.y };
      }
    }
    if (found) rings--;
  }
  return best ?? { x: want.at.x + STEP * MAX_RINGS, y: want.at.y };
}

interface Plan {
  /** Placement order: parents before children, ids breaking ties, a cycle broken at its lowest id. */
  order: number[];
  /** Each piece's links to pieces earlier in the order, best kind first. */
  parents: Map<number, MapLink[]>;
}

function planOrder(ids: ReadonlySet<number>, links: readonly MapLink[]): Plan {
  const out = new Map<number, MapLink[]>();
  for (const l of links) {
    if (!ids.has(l.from) || !ids.has(l.to) || l.to === l.from) continue;
    out.set(l.from, [...(out.get(l.from) ?? []), l]);
  }
  const order: number[] = [];
  const done = new Set<number>();
  const parents = new Map<number, MapLink[]>();
  let left = [...ids].sort((a, b) => a - b);
  while (left.length) {
    const next = left.find((id) => (out.get(id) ?? []).every((l) => done.has(l.to))) ?? left[0]!;
    const ls = (out.get(next) ?? []).filter((l) => done.has(l.to)).sort((a, b) => KIND_RANK[a.kind] - KIND_RANK[b.kind] || a.to - b.to);
    if (ls.length) parents.set(next, ls);
    order.push(next);
    done.add(next);
    left = left.filter((id) => id !== next);
  }
  return { order, parents };
}

/** The pieces placed around the goal rather than beside another piece: those with no link to a piece placed before them. */
export function rootsOf(ids: ReadonlySet<number>, links: readonly MapLink[]): Set<number> {
  const { parents } = planOrder(ids, links);
  return new Set([...ids].filter((id) => !parents.has(id)));
}

/** Hops along links, either way, from `focusId` to each piece the links reach. The view draws 0 and 1 in full and folds
 *  the rest to title chips; a piece the focus cannot reach is absent. */
export function foldDistance(focusId: number, links: readonly MapLink[]): Map<number, number> {
  const next = new Map<number, number[]>();
  for (const l of links) {
    next.set(l.from, [...(next.get(l.from) ?? []), l.to]);
    next.set(l.to, [...(next.get(l.to) ?? []), l.from]);
  }
  const hops = new Map<number, number>([[focusId, 0]]);
  const queue = [focusId];
  for (let i = 0; i < queue.length; i++) {
    const id = queue[i]!;
    for (const n of next.get(id) ?? []) {
      if (hops.has(n)) continue;
      hops.set(n, hops.get(id)! + 1);
      queue.push(n);
    }
  }
  return hops;
}

interface Ctx {
  parents: Map<number, MapLink[]>;
  boxes: Map<number, Box>;
  rank: Map<number, number>;
}

/** Where a piece wants to go: beside the placed piece it links to first, pulled toward all of them. */
function wantFor(p: MapPiece, ctx: Ctx): Want {
  const outs = ctx.parents.get(p.id) ?? [];
  const pull = outs.map((l) => centre(ctx.boxes.get(l.to)!));
  const first = outs[0];
  if (first) {
    const at = pull[0]!;
    const outward = Math.hypot(at.x, at.y) < 1 ? null : Math.atan2(at.y, at.x);
    return { at, pull, facing: first.kind === 'version_of' ? 0 : outward, turn: TURN_CHILD };
  }
  const origin = { x: 0, y: 0 };
  return { at: origin, pull: [origin], facing: -Math.PI / 2 + GOLDEN * ctx.rank.get(p.id)!, turn: TURN_ROOT };
}

/** The slot ignoring pins of pieces placed later, unless that slot touches one; then the slot among everything placed. */
function slotAmong(p: MapPiece, want: Want, placed: readonly Box[], pins: ReadonlyMap<number, Box>, pos: ReadonlyMap<number, number>): Pt {
  const ahead = new Set([...pins].filter(([id]) => pos.get(id)! > pos.get(p.id)!).map(([, b]) => b));
  const early = placed.filter((b) => !ahead.has(b));
  const at = slotFor(p.size, want, early);
  const box = { x: at.x, y: at.y, w: p.size.w, h: p.size.h };
  return clear(box, placed) ? at : slotFor(p.size, want, placed);
}

const byOrder = (a: MapPiece, b: MapPiece): number => a.order - b.order || a.id - b.id;

/** Each piece's top-left and size, and the links it was placed under. Pins stay exactly where pinned; a piece whose
 *  links are unchanged and whose previous position is clear stays there; the rest are placed by their links. No two
 *  boxes, nor a box and the goal, come within `GAP` of each other (a pin the person put on the goal or on another pin is
 *  theirs to keep). */
export function layoutMindmap(inp: MindmapInput): Map<number, Laid> {
  const sorted = [...inp.pieces].sort(byOrder);
  const goal = { x: -inp.goal.w / 2, y: -inp.goal.h / 2, w: inp.goal.w, h: inp.goal.h };
  const placed: Box[] = [goal];
  const boxes = new Map<number, Laid>();
  const { order, parents } = planOrder(new Set(sorted.map((p) => p.id)), inp.links);
  const underOf = (id: number): string => (parents.get(id) ?? []).map((l) => `${l.kind}:${l.to}`).join(',');
  const put = (p: MapPiece, at: Pt): void => {
    const box = { x: at.x, y: at.y, w: p.size.w, h: p.size.h, under: underOf(p.id) };
    boxes.set(p.id, box);
    placed.push(box);
  };
  for (const p of sorted) if (p.pin) put(p, p.pin);
  const byId = new Map(sorted.map((p) => [p.id, p]));
  // A piece stays only if its links are unchanged and every piece it is placed under stayed (a pin counts as staying),
  // so a piece placed again takes its descendants with it. One nudged off an occupied spot has moved.
  const kept = new Set(sorted.filter((p) => p.pin).map((p) => p.id));
  for (const id of order) {
    const p = byId.get(id)!;
    const was = p.pin ? undefined : inp.previous?.get(id);
    if (!was || was.under !== underOf(id) || !(parents.get(id) ?? []).every((l) => kept.has(l.to))) continue;
    const here = { x: was.x, y: was.y, w: p.size.w, h: p.size.h };
    if (clear(here, placed)) {
      put(p, was);
      kept.add(id);
    } else {
      const c = centre(here);
      put(p, slotFor(p.size, { at: c, pull: [c], facing: null, turn: 0 }, placed));
    }
  }
  const ctx: Ctx = { parents, boxes, rank: new Map(sorted.map((p, i) => [p.id, i])) };
  const pos = new Map(order.map((id, i) => [id, i]));
  const later = new Map(sorted.filter((p) => p.pin).map((p) => [p.id, boxes.get(p.id)!]));
  for (const id of order) {
    const p = byId.get(id)!;
    if (boxes.has(id)) continue;
    put(p, slotAmong(p, wantFor(p, ctx), placed, later, pos));
  }
  return boxes;
}
