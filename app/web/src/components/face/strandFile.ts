// The hair's strand file: little-endian uint32 strand count and uint32 points per strand, then x y z float32 per
// point, strand after strand, in the head bone's frame at rest (glTF metres, y up). The prototype's JSON form
// (`{"strands": [[[x, y, z], ...], ...]}`) is packed into it once; the page reads this.
export interface Strands {
  count: number;
  points: number;
  /** x y z of every point, strand after strand. */
  xyz: Float32Array;
}

const HEADER = 8;

export function packStrands(strands: readonly (readonly (readonly number[])[])[]): ArrayBuffer {
  const points = strands[0]?.length ?? 0;
  if (strands.some((s) => s.length !== points)) throw new Error('every strand needs the same number of points');
  const buf = new ArrayBuffer(HEADER + strands.length * points * 12);
  const view = new DataView(buf);
  view.setUint32(0, strands.length, true);
  view.setUint32(4, points, true);
  let at = HEADER;
  for (const s of strands) for (const p of s) for (let k = 0; k < 3; k++, at += 4) view.setFloat32(at, p[k] ?? 0, true);
  return buf;
}

export function readStrands(buf: ArrayBuffer): Strands {
  if (buf.byteLength < HEADER) throw new Error('strand file: shorter than its header');
  const view = new DataView(buf);
  const count = view.getUint32(0, true);
  const points = view.getUint32(4, true);
  if (buf.byteLength !== HEADER + count * points * 12) throw new Error('strand file: length does not match its header');
  const xyz = new Float32Array(count * points * 3);
  for (let i = 0; i < xyz.length; i++) xyz[i] = view.getFloat32(HEADER + i * 4, true);
  return { count, points, xyz };
}
