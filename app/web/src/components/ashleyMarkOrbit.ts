// The spark's elliptical orbit as rotations, so it animates on transforms only. A rotation by t of the point (a,0) under scaleY(b/a)
// is the point (a cos t, b sin t) of the ellipse; a rotation's angle is not arc length, so the easing maps arc length to angle.
/** The two sparks' ellipses (semi-axes a, b), their radius and where each rests, as a fraction of its perimeter. */
export const SPARKS = {
  a: { a: 38, b: 11.5, r: 2.3, rest: 0.18 },
  b: { a: 33, b: 8, r: 1.6, rest: 0.6 },
} as const;

const TURN = 2 * Math.PI;
const STEPS = 2048;
const SAMPLES = 64;

/** Arc length along the ellipse (a, b), as a fraction of its perimeter, for each of STEPS equal steps of the angle t. */
const tables = new Map<string, number[]>();
function arcTable(a: number, b: number): number[] {
  const key = `${a},${b}`;
  const cached = tables.get(key);
  if (cached) return cached;
  const table = [0];
  for (let i = 1; i <= STEPS; i++) {
    const t = ((i - 0.5) / STEPS) * TURN;
    table.push(table[i - 1]! + Math.hypot(a * Math.sin(t), b * Math.cos(t)));
  }
  const total = table[STEPS]!;
  const arc = table.map((v) => v / total);
  tables.set(key, arc);
  return arc;
}

/** The angle, as a fraction of a turn, at which the point has gone `s` of the perimeter. */
export function turnAt(a: number, b: number, s: number): number {
  const arc = arcTable(a, b);
  let lo = 0;
  let hi = STEPS;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (arc[mid]! <= s) lo = mid;
    else hi = mid;
  }
  const span = arc[hi]! - arc[lo]!;
  return (lo + (span > 0 ? (s - arc[lo]!) / span : 0)) / STEPS;
}

/** CSS cubic-bezier(x1,y1,x2,y2) as a function of progress. */
export function bezier(x1: number, y1: number, x2: number, y2: number): (x: number) => number {
  const at = (u: number, p1: number, p2: number) => 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u * u * p2 + u ** 3;
  return (x) => {
    let lo = 0;
    let hi = 1;
    for (let i = 0; i < 40; i++) {
      const mid = (lo + hi) / 2;
      if (at(mid, x1, x2) < x) lo = mid;
      else hi = mid;
    }
    return at((lo + hi) / 2, y1, y2);
  };
}

/** A `linear()` easing that carries `ease`d progress along the ellipse at constant speed per unit of eased progress, as angle. */
export function orbitEasing(a: number, b: number, ease: (x: number) => number = (x) => x): string {
  const points = Array.from({ length: SAMPLES + 1 }, (_, i) => turnAt(a, b, ease(i / SAMPLES)).toFixed(4));
  return `linear(${points.join(',')})`;
}
