// The face's state from frame to frame: the lip shape easing toward the sounding viseme, the expression fading
// between moods and rest poses, blinks, small glances, the head's sway, gestures and turn. Pure: time comes in as
// `dt` and chance as `random`, so a run repeats.
import { FACE, type FaceData, type Gesture, type Span } from './faceData.ts';
import { gestureOffset, type HeadTurn } from './gestures.ts';
import type { FaceInput } from './input.ts';
import { blend, type ExprVec, type Rig } from './weights.ts';

export interface Frame {
  weights: Float32Array;
  head: HeadTurn;
}

const ease = (dt: number, s: number) => 1 - Math.exp(-dt / s);
const smooth = (k: number) => k * k * (3 - 2 * k);
const between = (random: () => number, { min, max }: Span) => min + random() * (max - min);

function copyExpr(e: ExprVec): ExprVec {
  return { ...e, w: Float32Array.from(e.w) };
}

export class FaceMotion {
  private readonly lip: Float32Array;
  private readonly expr: Float32Array;
  private readonly weights: Float32Array;
  private from: ExprVec;
  private to: ExprVec;
  private fade = 1;
  private now: ExprVec;
  private talk = 0;
  private blinkIn: number;
  private blinkT = -1;
  private glanceIn: number;
  private glance = { x: 0, y: 0, tx: 0, ty: 0 };
  private time = 0;
  private head: HeadTurn = { roll: 0, yaw: 0, pitch: 0 };
  private gesture: { kind: Gesture; t: number } | null = null;
  private lastSeq: number | null = null;
  private readonly rig: Rig;
  private readonly random: () => number;
  private readonly d: FaceData;

  constructor(rig: Rig, random: () => number = Math.random, d: FaceData = FACE) {
    this.rig = rig;
    this.random = random;
    this.d = d;
    const n = rig.names.length;
    this.lip = new Float32Array(n);
    this.expr = new Float32Array(n);
    this.weights = new Float32Array(n);
    this.to = rig.rests.idle;
    this.from = this.to;
    this.now = copyExpr(this.to);
    this.blinkIn = between(random, d.blink.everyS);
    this.glanceIn = between(random, d.glance.everyS);
  }

  step(input: FaceInput, dt: number): Frame {
    this.time += dt;
    this.stepLip(input, dt);
    this.stepExpression(input, dt);
    const blink = this.stepBlink(dt);
    if (!input.reduced) this.stepGlance(dt);
    const gx = this.now.gx + this.glance.x + input.gaze.x * this.d.expression.gaze;
    const gy = this.now.gy + this.glance.y + input.gaze.y * this.d.expression.gaze;
    blend(this.rig, { lip: this.lip, expr: this.now.w, talk: this.talk, blink, gx, gy }, this.weights, this.d);
    return { weights: this.weights, head: this.stepHead(input, dt) };
  }

  private stepLip(input: FaceInput, dt: number) {
    const target = input.viseme === null ? null : this.rig.visemes[input.viseme];
    const up = ease(dt, this.d.lip.attackS);
    const down = ease(dt, this.d.lip.releaseS);
    for (let i = 0; i < this.lip.length; i++) {
      const t = target ? target[i]! : 0;
      this.lip[i]! += (t - this.lip[i]!) * (t > this.lip[i]! ? up : down);
    }
    this.talk += ((input.viseme === null ? 0 : 1) - this.talk) * ease(dt, this.d.talkEaseS);
  }

  private stepExpression(input: FaceInput, dt: number) {
    const target = input.mood ? this.rig.moods[input.mood] : this.rig.rests[input.pose === 'unreachable' ? 'idle' : input.pose];
    if (target !== this.to) {
      this.from = copyExpr(this.now);
      this.to = target;
      this.fade = 0;
    }
    this.fade = Math.min(1, this.fade + dt / this.d.moodFadeS);
    const k = smooth(this.fade);
    const { from, to, now } = this;
    for (let i = 0; i < now.w.length; i++) now.w[i] = from.w[i]! + (to.w[i]! - from.w[i]!) * k;
    for (const f of ['gx', 'gy', 'roll', 'yaw', 'pitch'] as const) now[f] = from[f] + (to[f] - from[f]) * k;
  }

  private stepBlink(dt: number): number {
    this.blinkIn -= dt;
    if (this.blinkIn <= 0 && this.blinkT < 0) {
      this.blinkT = 0;
      this.blinkIn = between(this.random, this.d.blink.everyS);
    }
    if (this.blinkT < 0) return 0;
    this.blinkT += dt;
    const p = this.blinkT / this.d.blink.s;
    if (p >= 1) {
      this.blinkT = -1;
      return 0;
    }
    return Math.sin(p * Math.PI);
  }

  private stepGlance(dt: number) {
    const g = this.glance;
    const c = this.d.glance;
    this.glanceIn -= dt;
    if (this.glanceIn <= 0) {
      g.tx = (this.random() - 0.5) * c.x;
      g.ty = (this.random() - 0.5) * c.y;
      this.glanceIn = between(this.random, c.everyS);
    }
    const a = ease(dt, c.s);
    g.x += (g.tx - g.x) * a;
    g.y += (g.ty - g.y) * a;
  }

  private gestureTurn(input: FaceInput, dt: number): HeadTurn | null {
    const asked = input.gesture;
    if (asked && asked.seq !== this.lastSeq) {
      this.lastSeq = asked.seq;
      this.gesture = input.reduced ? null : { kind: asked.kind, t: 0 };
    }
    if (!this.gesture || input.reduced) return null;
    this.gesture.t += dt;
    const p = this.gesture.t / (this.d.gestures[this.gesture.kind].ms / 1000);
    const kind = this.gesture.kind;
    if (p >= 1) this.gesture = null;
    return gestureOffset(kind, p);
  }

  private stepHead(input: FaceInput, dt: number): HeadTurn {
    const pose = this.d.expression.pose;
    const want = {
      roll: this.now.roll,
      yaw: this.now.yaw + input.gaze.x * this.d.look.yaw * pose,
      pitch: this.now.pitch - input.gaze.y * this.d.look.pitch * pose,
    };
    if (!input.reduced) {
      const t = this.time;
      want.roll += Math.sin(t * 0.53) * 0.025 + Math.sin(t * 1.31 + 1) * 0.01;
      want.yaw += Math.sin(t * 0.37 + 2) * 0.06 + Math.sin(t * 0.91) * 0.02;
      want.pitch += Math.sin(t * 0.45 + 4) * 0.03 + Math.sin(t * 1.1) * 0.01;
    }
    const g = this.gestureTurn(input, dt);
    if (g) for (const f of ['roll', 'yaw', 'pitch'] as const) want[f] += g[f];
    const a = input.reduced ? 1 : ease(dt, this.d.headEaseS);
    for (const f of ['roll', 'yaw', 'pitch'] as const) this.head[f] += (want[f] - this.head[f]) * a;
    return this.head;
  }
}
