// Strand hair in the head bone's frame: each strand drawn as a line, twice (a copy shifted a millimetre or two, since
// the groom alone read as too few), over a faint ribbon a few millimetres wide lying flat on the head, tapering to
// the tip. Overlapping ribbons build the volume; the lines keep the strand texture.
import {
  BufferAttribute, BufferGeometry, DoubleSide, Group, LineBasicMaterial, LineSegments, Mesh, MeshBasicMaterial, Vector3,
} from 'three';
import type { Strands } from '../strandFile';

/** Under the bloom threshold, so the lines read as lines. */
const STRAND_RGB = [0.34, 0.52, 0.74] as const;
const COPY = [0.001, 0.0025] as const;
const RIBBON = { root: 0.006, tip: 0.0018, alpha: 0.32 } as const;

type Pt = [number, number, number];

const jitter = (i: number) => {
  const x = Math.sin(i * 91.7 + 1.3) * 43758.5453;
  return x - Math.floor(x);
};

function withCopies(s: Strands): Pt[][] {
  const out: Pt[][] = [];
  for (let i = 0; i < s.count; i++) {
    out.push(Array.from({ length: s.points }, (_, k) => {
      const o = (i * s.points + k) * 3;
      return [s.xyz[o]!, s.xyz[o + 1]!, s.xyz[o + 2]!];
    }));
  }
  const copies = out.map((st, i) => {
    const a = jitter(i) * 6.2832;
    const r = COPY[0] + jitter(i + 0.5) * (COPY[1] - COPY[0]);
    const dx = Math.cos(a) * r, dy = (jitter(i + 0.25) - 0.5) * r, dz = Math.sin(a) * r;
    return st.map((q): Pt => [q[0] + dx, q[1] + dy, q[2] + dz]);
  });
  return out.concat(copies);
}

function strandLines(pts: Pt[][]): LineSegments {
  const n = pts[0]?.length ?? 0;
  const pos = new Float32Array(pts.length * (n - 1) * 6);
  const col = new Float32Array(pts.length * (n - 1) * 8);
  let pi = 0, ci = 0;
  const put = (p: Pt, t: number) => {
    pos[pi++] = p[0]; pos[pi++] = p[1]; pos[pi++] = p[2];
    const k = 1.25 * (1 - 0.35 * t);
    col[ci++] = STRAND_RGB[0] * k; col[ci++] = STRAND_RGB[1] * k; col[ci++] = STRAND_RGB[2] * k; col[ci++] = 0.9 - 0.5 * t;
  };
  for (const s of pts) for (let i = 0; i < n - 1; i++) { put(s[i]!, i / (n - 1)); put(s[i + 1]!, (i + 1) / (n - 1)); }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(pos, 3));
  g.setAttribute('color', new BufferAttribute(col, 4));
  const l = new LineSegments(g, new LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, depthTest: true }));
  l.frustumCulled = false;
  l.renderOrder = 5; // after the head's surface (1), hull (2), patch wire (3) and ribbons (4)
  return l;
}

function ribbons(pts: Pt[][]): Mesh {
  const n = pts[0]?.length ?? 0;
  const c = new Vector3();
  for (const s of pts) c.add(new Vector3(...s[0]!));
  c.divideScalar(pts.length);
  c.y -= 0.04; // about the middle of the skull, under the roots
  const pos = new Float32Array(pts.length * n * 6);
  const col = new Float32Array(pts.length * n * 8);
  const idx: number[] = [];
  const p = new Vector3(), q = new Vector3(), tan = new Vector3(), out = new Vector3(), side = new Vector3();
  let v = 0;
  pts.forEach((s, si) => {
    const shade = 0.6 + 0.35 * ((si * 0.618034) % 1);
    for (let i = 0; i < n; i++) {
      p.fromArray(s[i]!);
      q.fromArray(s[Math.min(i + 1, n - 1)]!).sub(i < n - 1 ? p : tan.fromArray(s[i - 1]!));
      tan.copy(q).normalize();
      out.copy(p).sub(c).normalize();
      side.crossVectors(tan, out).normalize();
      const t = i / (n - 1);
      const w = (RIBBON.root + (RIBBON.tip - RIBBON.root) * t) / 2, k = shade * (1 - 0.3 * t), a = RIBBON.alpha * (1 - 0.6 * t);
      for (const sg of [-1, 1]) {
        pos.set([p.x + side.x * w * sg, p.y + side.y * w * sg, p.z + side.z * w * sg], v * 3);
        col.set([STRAND_RGB[0] * k, STRAND_RGB[1] * k, STRAND_RGB[2] * k, a], v * 4);
        v++;
      }
      if (i < n - 1) { const b = v - 2; idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); }
    }
  });
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(pos, 3));
  g.setAttribute('color', new BufferAttribute(col, 4));
  g.setIndex(idx);
  const m = new Mesh(g, new MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: DoubleSide }));
  m.frustumCulled = false;
  m.renderOrder = 4;
  return m;
}

export function strandHair(s: Strands): Group {
  const pts = withCopies(s);
  const grp = new Group();
  grp.add(ribbons(pts), strandLines(pts));
  return grp;
}
