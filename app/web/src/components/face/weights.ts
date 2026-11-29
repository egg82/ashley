// Turns face.json's tables into weight vectors over one mesh's morph names, and mixes one frame's parts into the
// weights the mesh gets, with the clamps #241 requires.
import { FACE, FACE_VISEMES, MOODS, REST_POSES, type Expression, type FaceData, type FaceViseme, type Mood, type RestPose, type Weights } from './faceData.ts';

/** Morph indices a table key names: an exact name; `x_L`/`x_R` as `xLeft`/`xRight`; a bare `x` as both sides. */
export function indexer(names: readonly string[]): (key: string) => number[] {
  const at = new Map(names.map((n, i) => [n, i]));
  const found = (...keys: string[]) => keys.flatMap((k) => (at.has(k) ? [at.get(k)!] : []));
  return (key) => {
    if (at.has(key)) return [at.get(key)!];
    const side = /^(.*)_([LR])$/.exec(key);
    if (side) return found(side[1] + (side[2] === 'L' ? 'Left' : 'Right'));
    return found(`${key}Left`, `${key}Right`);
  };
}

export function toVector(names: readonly string[], table: Weights, scale = 1): Float32Array {
  const idx = indexer(names);
  const v = new Float32Array(names.length);
  for (const [k, x] of Object.entries(table)) for (const i of idx(k)) v[i] = (x ?? 0) * scale;
  return v;
}

/** An expression scaled for playing: weights at the mood scale, head and gaze at the pose and gaze scales. */
export interface ExprVec {
  w: Float32Array;
  gx: number;
  gy: number;
  roll: number;
  yaw: number;
  pitch: number;
}

function expressionVector(names: readonly string[], e: Expression, s: FaceData['expression']): ExprVec {
  return {
    w: toVector(names, e.w, s.mood),
    gx: (e.gaze?.x ?? 0) * s.gaze,
    gy: (e.gaze?.y ?? 0) * s.gaze,
    roll: (e.head?.roll ?? 0) * s.pose,
    yaw: (e.head?.yaw ?? 0) * s.pose,
    pitch: (e.head?.pitch ?? 0) * s.pose,
  };
}

export interface Rig {
  names: readonly string[];
  visemes: Record<FaceViseme, Float32Array>;
  moods: Record<Mood, ExprVec>;
  rests: Record<RestPose, ExprVec>;
  /** The resting face (half-smile at the rest scale, lids a little down), under everything else. */
  rest: Float32Array;
  mouth: Uint8Array;
  blink: number[];
  close: number[];
  jaw: number[];
  look: { up: number[]; down: number[]; outL: number[]; inR: number[]; inL: number[]; outR: number[] };
}

function table<K extends string, V>(keys: readonly K[], f: (k: K) => V): Record<K, V> {
  return Object.fromEntries(keys.map((k) => [k, f(k)])) as Record<K, V>;
}

export function compileRig(names: readonly string[], d: FaceData = FACE): Rig {
  const idx = indexer(names);
  const moods = table(MOODS, (m) => expressionVector(names, d.moods[m], d.expression));
  const lids = toVector(names, d.lidRest);
  const restFace = toVector(names, d.restFace, d.expression.rest);
  return {
    names,
    visemes: table(FACE_VISEMES, (v) => toVector(names, d.visemes[v])),
    moods,
    rests: table(REST_POSES, (p) => {
      const r = d.rests[p];
      return typeof r === 'string' ? moods[r] : expressionVector(names, r, d.expression);
    }),
    rest: restFace.map((x, i) => x + lids[i]!),
    mouth: Uint8Array.from(names, (n) => (/^(mouth|jaw)/.test(n) ? 1 : 0)),
    blink: idx('eyeBlink'),
    close: idx('mouthClose'),
    jaw: idx('jawOpen'),
    look: {
      up: idx('eyeLookUp'), down: idx('eyeLookDown'),
      outL: idx('eyeLookOut_L'), inR: idx('eyeLookIn_R'), inL: idx('eyeLookIn_L'), outR: idx('eyeLookOut_R'),
    },
  };
}

/** One frame's parts: the smoothed lip shape, the current expression's weights, how far into talking she is (0..1),
 * the blink (0..1) and the gaze. */
export interface Mix {
  lip: Float32Array;
  expr: Float32Array;
  talk: number;
  blink: number;
  gx: number;
  gy: number;
}

const unit = (v: number) => Math.min(1, Math.max(0, v));

function raise(out: Float32Array, at: number[], v: number) {
  for (const i of at) out[i] = Math.max(out[i]!, v);
}

/** The weights the mesh gets. A mood's mouth shrinks while she talks so speech wins; `mouthClose` never exceeds
 * `jawOpen`, since it is relative to the open jaw and would otherwise lift the lower lip through the upper one. */
export function blend(rig: Rig, m: Mix, out: Float32Array, d: FaceData = FACE): Float32Array {
  const mouthScale = 1 - (1 - d.moodMouthWhileTalking) * m.talk;
  for (let i = 0; i < out.length; i++) {
    out[i] = Math.min(1, m.lip[i]! + (m.expr[i]! + rig.rest[i]!) * (rig.mouth[i] ? mouthScale : 1));
  }
  raise(out, rig.blink, m.blink);
  const jaw = rig.jaw.reduce((most, j) => Math.max(most, out[j]!), 0);
  for (const i of rig.close) out[i] = Math.min(out[i]!, jaw);
  raise(out, [...rig.look.outL, ...rig.look.inR], unit(m.gx));
  raise(out, [...rig.look.inL, ...rig.look.outR], unit(-m.gx));
  raise(out, rig.look.up, unit(m.gy));
  raise(out, rig.look.down, unit(-m.gy));
  return out;
}
