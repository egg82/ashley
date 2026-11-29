// The face's numbers: viseme and mood weights (ARKit units; a bare name sets both sides, `_L`/`_R` one), the rest
// pose for each of her states, gesture lengths and the expression scales #241 fixes. One home: the renderer and CSS
// read them from here and never repeat them.
import data from './face.json' with { type: 'json' };

/** Her moods, a closed list. Mirrors the reply's `Mood` enum until the contract carries it (#244 step 6). */
export const MOODS = ['neutral', 'happy', 'amused', 'thinking', 'confused', 'concerned', 'surprised'] as const;
export type Mood = (typeof MOODS)[number];

export const GESTURES = ['nod', 'tilt', 'shake'] as const;
export type Gesture = (typeof GESTURES)[number];

/** Mouth shapes, named as `speech/visemes.ts` names them (#244 step 7). */
export const FACE_VISEMES = ['aa', 'ee', 'oh', 'oo', 'fv', 'mbp', 'consonant', 'rest'] as const;
export type FaceViseme = (typeof FACE_VISEMES)[number];

/** Her states that have a face; `unreachable` shows the grey mark instead. */
export const REST_POSES = ['idle', 'listening', 'thinking', 'speaking'] as const;
export type RestPose = (typeof REST_POSES)[number];

export type Weights = Partial<Record<string, number>>;
export interface Span {
  min: number;
  max: number;
}

/** A held expression: morph weights, plus a head pose in radians and a gaze in -1..1, all before scaling. */
export interface Expression {
  w: Weights;
  gaze?: { x?: number; y?: number };
  head?: { roll?: number; yaw?: number; pitch?: number };
}

export interface FaceData {
  expression: { mood: number; pose: number; gaze: number; rest: number };
  moodMouthWhileTalking: number;
  moodFadeS: number;
  lip: { attackS: number; releaseS: number };
  lidRest: Weights;
  restFace: Weights;
  visemes: Record<FaceViseme, Weights>;
  moods: Record<Mood, Expression>;
  /** A mood's name, or an expression of its own. */
  rests: Record<RestPose, Mood | Expression>;
  gestures: Record<Gesture, { ms: number }>;
  /** Head turn, radians, at a gaze of 1 before the pose scale. */
  look: { yaw: number; pitch: number };
  /** Seconds between blinks, and a blink's length. */
  blink: { everyS: Span; s: number };
  /** Seconds between small glances, how far they reach (-x/2..x/2), and how fast the eyes get there. */
  glance: { everyS: Span; x: number; y: number; s: number };
  headEaseS: number;
  talkEaseS: number;
  transition: { growMs: number; shrinkMs: number; reducedFadeMs: number };
}

export const FACE = data as FaceData;

/** Every closed-list value with no row in `d`, as `table.value`. */
export function missingRows(d: FaceData): string[] {
  const lists: [string, readonly string[], object][] = [
    ['moods', MOODS, d.moods],
    ['visemes', FACE_VISEMES, d.visemes],
    ['rests', REST_POSES, d.rests],
    ['gestures', GESTURES, d.gestures],
  ];
  return lists.flatMap(([table, values, rows]) => values.filter((v) => !(v in rows)).map((v) => `${table}.${v}`));
}
