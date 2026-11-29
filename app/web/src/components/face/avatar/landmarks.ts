// Places found on her at rest: eye and mouth centres (patches keep off them), the regions a wire patch starts on, the
// nose ridge, the painted brows, and the lash lines along the lid margins.
import { Box3, BufferAttribute, MathUtils, Matrix4, Vector3, type Bone, type Mesh } from 'three';
import type { Uniforms } from '../holo/uniforms';

/** Painted brows: inner, peak, tail per side, placed from the eye in units of eye spacing (x outward, y up), and
 * half-widths in metres at each. Full at the inner end, thinning toward the tail. */
const BROW = { pts: [[-0.25, 0.27], [0.17, 0.385], [0.4, 0.29]], w: [0.0024, 0.0019, 0.001] } as const;
/** Lash weights on the upper and lower lid, how far from an eye centre a lid margin lies (m), and how the weight
 * spreads ring by ring off the hole's hidden edge onto the visible lid. */
const LASH = { upper: 1, lower: 0.35, reach: 0.022, rings: [1, 1, 1, 0.85, 0.5] } as const;

export const isEye = (name: string) => /high-poly|eye(?!brow|lash)/i.test(name);

function centre(m: Mesh, keep: (v: Vector3) => boolean): Vector3 | null {
  const bb = new Box3();
  const p = m.geometry.attributes.position!;
  const v = new Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld);
    if (keep(v)) bb.expandByPoint(v);
  }
  return bb.isEmpty() ? null : bb.getCenter(new Vector3());
}

/** The front-most skin vertex within `r` of (x, y), world space. */
function front(skin: Mesh, x: number, y: number, r: number): Vector3 | null {
  const p = skin.geometry.attributes.position!;
  const v = new Vector3();
  let best: Vector3 | null = null;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(skin.matrixWorld);
    if (Math.hypot(v.x - x, v.y - y) < r && (!best || v.z > best.z)) best = v.clone();
  }
  return best;
}

/** Cheeks, nose, forehead, jaw sides, chin: placed from the eyes and mouth (glTF faces +z), snapped to the skin. */
function patchRegions(skin: Mesh, eL: Vector3, eR: Vector3, mouth: Vector3, inv: Matrix4): Vector3[] {
  const mid = eL.clone().add(eR).multiplyScalar(0.5);
  const o = Math.sign(eR.x - eL.x);
  const sp = Math.abs(eR.x - eL.x);
  const want: [Vector3, number, number][] = [
    [eL, -o * 0.25, -0.035], [eR, o * 0.25, -0.035], [mid, 0, -0.028], [mid, 0, 0.05],
    [mouth, -o * 0.75, 0.005], [mouth, o * 0.75, 0.005], [mouth, 0, -0.04], [mid, 0, 0.085],
  ];
  return want.flatMap(([b, dx, dy]) => {
    const f = front(skin, b.x + dx * sp, b.y + dy, 0.006);
    return f ? [f.applyMatrix4(inv)] : [];
  });
}

/** Finds the landmarks and writes them into the uniforms; returns the patch regions (head frame). */
export function placeLandmarks(found: Mesh[], head: Bone, midX: number, u: Uniforms): Vector3[] {
  const inv = new Matrix4().copy(head.matrixWorld).invert();
  const eye = found.find((m) => isEye(m.name));
  const teeth = found.find((m) => /teeth/i.test(m.name));
  const skin = found.find((m) => m.name === 'Human');
  const eL = eye ? centre(eye, (p) => p.x < midX) : null;
  const eR = eye ? centre(eye, (p) => p.x >= midX) : null;
  const mouth = teeth ? centre(teeth, () => true) : eL && eR ? eL.clone().add(eR).multiplyScalar(0.5).add(new Vector3(0, -0.065, 0.01)) : null;
  let regions: Vector3[] = [];
  if (eL && eR && mouth && skin) {
    regions = patchRegions(skin, eL, eR, mouth, inv);
    const mid = eL.clone().add(eR).multiplyScalar(0.5);
    const nb = front(skin, mid.x, mid.y + 0.012, 0.005);
    const nt = front(skin, mid.x, mid.y - 0.032, 0.005);
    if (nb && nt) {
      u.uNose.value[0]!.copy(nb.applyMatrix4(inv));
      u.uNose.value[1]!.copy(nt.applyMatrix4(inv));
    }
  }
  if (eL && eR) {
    if (skin) markLids(skin, [eL, eR]);
    placeBrows(eL, eR, u);
  } else u.uBrowW.value.set(0, 0, 0);
  ([[eL, 0.024], [eR, 0.024], [mouth, 0.034]] as const).forEach(([c, r], i) => {
    const hole = u.uHoles.value[i]!;
    if (c) hole.set(...(c.clone().applyMatrix4(inv).toArray() as [number, number, number]), r);
    else hole.set(0, 0, 0, 0);
  });
  return regions;
}

function placeBrows(eL: Vector3, eR: Vector3, u: Uniforms) {
  const sp = Math.abs(eR.x - eL.x);
  const o = Math.sign(eR.x - eL.x);
  ([[eL, -o], [eR, o]] as const).forEach(([e, out], si) =>
    BROW.pts.forEach(([dx, dy], k) => u.uBrow.value[si * 3 + k]!.set(e.x + out * dx * sp, e.y + dy * sp, e.z)));
  u.uBrowW.value.set(...BROW.w);
}

/** Lid margins are skin boundary edges (used by one triangle) near an eye. Their weight rides the vertex, so the lash
 * line closes with the lid; upper lids weigh more toward the outer corner. */
function markLids(skin: Mesh, eyes: [Vector3, Vector3]) {
  const g = skin.geometry;
  const p = g.attributes.position!;
  const idx = g.index;
  const n = p.count;
  const lid = new Float32Array(n);
  if (idx) {
    const edges = new Map<number, number>();
    const key = (a: number, b: number) => (a < b ? a * n + b : b * n + a);
    for (let t = 0; t < idx.count; t += 3) {
      for (const [a, b] of [[0, 1], [1, 2], [2, 0]] as const) {
        const k = key(idx.getX(t + a), idx.getX(t + b));
        edges.set(k, (edges.get(k) ?? 0) + 1);
      }
    }
    const v = new Vector3();
    const mid = eyes[0].clone().add(eyes[1]).multiplyScalar(0.5);
    for (const [k, c] of edges) {
      if (c !== 1) continue;
      for (const i of [Math.floor(k / n), k % n]) {
        v.fromBufferAttribute(p, i).applyMatrix4(skin.matrixWorld);
        const e = v.distanceTo(eyes[0]) < v.distanceTo(eyes[1]) ? eyes[0] : eyes[1];
        if (v.distanceTo(e) > LASH.reach) continue;
        const out = ((v.x - e.x) * Math.sign(e.x - mid.x)) / LASH.reach;
        lid[i] = v.y > e.y ? LASH.upper * (0.7 + 0.5 * MathUtils.smoothstep(out, -0.2, 0.8)) : LASH.lower;
      }
    }
    spreadRings(lid, idx.array, idx.count);
  }
  g.setAttribute('lid', new BufferAttribute(lid, 1));
}

/** The hole's own edge tucks in against the eyeball, out of sight; spread the weight a few rings out. */
function spreadRings(lid: Float32Array, index: ArrayLike<number>, count: number) {
  for (const f of LASH.rings) {
    const next = Float32Array.from(lid);
    for (let t = 0; t < count; t += 3) {
      const a = index[t]!, b = index[t + 1]!, c = index[t + 2]!;
      const w = Math.max(lid[a]!, lid[b]!, lid[c]!) * f;
      next[a] = Math.max(next[a]!, w);
      next[b] = Math.max(next[b]!, w);
      next[c] = Math.max(next[c]!, w);
    }
    lid.set(next);
  }
}
