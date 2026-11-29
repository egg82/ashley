// Uniforms every hologram material of one face shares, made once per face so two faces never share state.
import { Matrix4, Vector2, Vector3, Vector4 } from 'three';

/** Roaming wireframe patches: noise scale, brightness, how many at once, fade in/out (s), life and gap ranges (s),
 * radius range (m) and how far toward another region each roams. */
export const WIRE_PATCH = { scale: 36, gain: 0.24, spots: 3, fadeIn: 0.6, fadeOut: 0.8, life: [2, 3], gap: [0.2, 1.2], radius: [0.028, 0.042], travel: 0.9 } as const;

export function makeUniforms() {
  return {
    /** World to head bone frame, updated each frame. */
    uHeadInv: { value: new Matrix4() },
    /** Nose bridge and tip, head frame. */
    uNose: { value: [new Vector3(), new Vector3()] },
    /** Painted brows: inner, peak, tail per side, world space at rest. */
    uBrow: { value: Array.from({ length: 6 }, () => new Vector3()) },
    /** Brow half-widths at inner, peak, tail; x = 0 turns them off. */
    uBrowW: { value: new Vector3() },
    /** x: height above which a bald scalp is dimmed, y: how much light it keeps (1 = none dimmed). */
    uCrown: { value: new Vector2(0, 1) },
    /** Paint the scalp the hair's colour under strands (1) or not (0). */
    uPaint: { value: 0 },
    /** Height below which she fades out, set per face. */
    uFadeY: { value: 0 },
    uRimGain: { value: 1.6 },
    uHullGain: { value: 1.35 },
    /** The wire patches' noise clock. */
    uWT: { value: 0 },
    /** Eyes and mouth, head frame; w = radius. Patches keep off them. */
    uHoles: { value: [new Vector4(), new Vector4(), new Vector4()] },
    uSpots: { value: Array.from({ length: WIRE_PATCH.spots }, () => new Vector4()) },
    uSpotR: { value: new Array<number>(WIRE_PATCH.spots).fill(0.03) },
  };
}

export type Uniforms = ReturnType<typeof makeUniforms>;
