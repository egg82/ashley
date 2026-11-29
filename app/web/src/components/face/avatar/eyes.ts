// The eye mesh has no textures, so its colours come from geometry, per eyeball, by angle from its forward (+z) axis:
// whites a little dimmer than the skin, a darker blue iris with a dark rim, a dark pupil and a small catchlight.
// Colours ride on the vertices, so the iris follows the gaze morphs.
import { BufferAttribute, MathUtils, Vector3, type BufferGeometry } from 'three';

/** Low enough to stay clear of the resting lid. */
const CATCH = new Vector3(0.28, 0.1, 0.95).normalize();
const S = MathUtils.smoothstep;

function colourOf(v: Vector3): [number, number, number] {
  const ang = Math.acos(MathUtils.clamp(v.z, -1, 1));
  const iris = 1 - S(ang, 0.44, 0.5);
  const rim = S(ang, 0.3, 0.46) * iris;
  const pupil = 1 - S(ang, 0.13, 0.18);
  const glint = 1 - S(v.angleTo(CATCH), 0.05, 0.085);
  let r = 0.17, g = 0.21, b = 0.26;
  const ir = 0.1 - 0.07 * rim, ig = 0.2 - 0.13 * rim, ib = 0.34 - 0.2 * rim;
  r += (ir - r) * iris; g += (ig - g) * iris; b += (ib - b) * iris;
  r += (0.012 - r) * pupil; g += (0.02 - g) * pupil; b += (0.035 - b) * pupil;
  r += (0.62 - r) * glint; g += (0.72 - g) * glint; b += (0.8 - b) * glint;
  return [r, g, b];
}

export function colourEyes(geo: BufferGeometry) {
  const p = geo.attributes.position!;
  const col = new Float32Array(p.count * 3);
  const v = new Vector3();
  for (const side of [-1, 1]) {
    const ids: number[] = [];
    const mn = new Vector3(1e9, 1e9, 1e9);
    const mx = mn.clone().negate();
    for (let i = 0; i < p.count; i++) {
      if (Math.sign(p.getX(i)) !== side) continue;
      ids.push(i);
      v.fromBufferAttribute(p, i);
      mn.min(v);
      mx.max(v);
    }
    const c = mn.add(mx).multiplyScalar(0.5);
    for (const i of ids) col.set(colourOf(v.fromBufferAttribute(p, i).sub(c).normalize()), i * 3);
  }
  geo.setAttribute('color', new BufferAttribute(col, 3));
}
