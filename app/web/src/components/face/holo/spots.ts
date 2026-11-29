// Roaming wireframe patches: each fades in on a face region (cheek, nose, forehead, jaw, chin; never the eyes), roams
// toward another and fades out, then waits a moment before the next.
import type { Vector3 } from 'three';
import { WIRE_PATCH, type Uniforms } from './uniforms';

interface Spot {
  t: number;
  life: number;
  wait: number;
  a: Vector3 | null;
  b: Vector3 | null;
}

const between = ([lo, hi]: readonly [number, number]) => lo + Math.random() * (hi - lo);
const pick = <T>(xs: T[]): T | undefined => xs[Math.floor(Math.random() * xs.length)];

export class Spots {
  private readonly spots: Spot[] = Array.from({ length: WIRE_PATCH.spots }, (_, i) => ({ t: 0, life: 0, wait: 0.05 + i * 0.9, a: null, b: null }));
  private readonly u: Uniforms;
  /** Regions a patch can start on, head frame at rest. */
  anchors: Vector3[] = [];

  constructor(u: Uniforms) {
    this.u = u;
  }

  /** `off`: no patches at all (reduced motion). */
  step(dt: number, off: boolean) {
    this.spots.forEach((s, i) => {
      const u = this.u.uSpots.value[i]!;
      if (off || !this.anchors.length) {
        u.w = 0;
        return;
      }
      if (s.wait > 0) {
        s.wait -= dt;
        u.w = 0;
        if (s.wait > 0) return;
        this.start(s, i);
      }
      s.t += dt;
      const p = s.t / s.life;
      if (p >= 1 || !s.a || !s.b) {
        s.wait = between(WIRE_PATCH.gap);
        u.w = 0;
        return;
      }
      const e = Math.min(1, s.t / WIRE_PATCH.fadeIn, (s.life - s.t) / WIRE_PATCH.fadeOut);
      const m = p * WIRE_PATCH.travel;
      u.set(s.a.x + (s.b.x - s.a.x) * m, s.a.y + (s.b.y - s.a.y) * m, s.a.z + (s.b.z - s.a.z) * m, e * e * (3 - 2 * e));
    });
  }

  private start(s: Spot, i: number) {
    const busy = this.spots.map((o) => o.a);
    s.a = pick(this.anchors.filter((a) => !busy.includes(a))) ?? null;
    s.b = pick(this.anchors.filter((a) => a !== s.a)) ?? null;
    s.t = 0;
    s.life = between(WIRE_PATCH.life);
    this.u.uSpotR.value[i] = between(WIRE_PATCH.radius);
  }
}
