// Gesture shapes: the head's offset in radians at progress p (0..1) through the gesture. Lengths are in face.json.
import type { Gesture } from './faceData.ts';

export interface HeadTurn {
  roll: number;
  yaw: number;
  pitch: number;
}

const SHAPES: Record<Gesture, (p: number) => HeadTurn> = {
  nod: (p) => ({ roll: 0, yaw: 0, pitch: Math.sin(p * Math.PI * 4) * 0.2 * (1 - p * 0.4) }),
  // A small, curious tilt: 0.3 rad of roll read as creepy.
  tilt: (p) => {
    const e = Math.sin(p * Math.PI);
    return { roll: e * 0.13, pitch: e * -0.03, yaw: e * 0.04 };
  },
  shake: (p) => ({ roll: 0, yaw: Math.sin(p * Math.PI * 6) * 0.3 * (1 - p * 0.5), pitch: 0 }),
};

const STILL: HeadTurn = { roll: 0, yaw: 0, pitch: 0 };

export function gestureOffset(g: Gesture, p: number): HeadTurn {
  if (p <= 0 || p >= 1) return STILL;
  return SHAPES[g](p);
}
