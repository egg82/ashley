// A small L-bracket as a binary glTF (two boxes), so a model piece's 3D view has something to draw in the harness.
function box(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): { p: number[]; n: number[]; i: number[] } {
  const faces: [number[], number[][]][] = [
    [[1, 0, 0], [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]]],
    [[-1, 0, 0], [[x0, y0, z1], [x0, y1, z1], [x0, y1, z0], [x0, y0, z0]]],
    [[0, 1, 0], [[x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0]]],
    [[0, -1, 0], [[x0, y0, z1], [x0, y0, z0], [x1, y0, z0], [x1, y0, z1]]],
    [[0, 0, 1], [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]],
    [[0, 0, -1], [[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]]],
  ];
  const p: number[] = [], n: number[] = [], i: number[] = [];
  faces.forEach(([normal, corners], f) => {
    corners.forEach((c) => { p.push(...c); n.push(...normal); });
    i.push(f * 4, f * 4 + 1, f * 4 + 2, f * 4, f * 4 + 2, f * 4 + 3);
  });
  return { p, n, i };
}

export function bracketGlb(): ArrayBuffer {
  const parts = [box(0, 0, 0, 0.215, 0.008, 0.04), box(0, 0, 0, 0.008, 0.154, 0.04)];
  const p: number[] = [], n: number[] = [], i: number[] = [];
  for (const part of parts) {
    const base = p.length / 3;
    p.push(...part.p); n.push(...part.n); i.push(...part.i.map((k) => k + base));
  }
  const pos = new Float32Array(p), nor = new Float32Array(n), idx = new Uint16Array(i);
  const pad = (len: number) => (4 - (len % 4)) % 4;
  const bin = new Uint8Array(pos.byteLength + nor.byteLength + idx.byteLength + pad(idx.byteLength));
  bin.set(new Uint8Array(pos.buffer), 0);
  bin.set(new Uint8Array(nor.buffer), pos.byteLength);
  bin.set(new Uint8Array(idx.buffer), pos.byteLength + nor.byteLength);
  const min = [0, 0, 0], max = [0.215, 0.154, 0.04];
  const json = JSON.stringify({
    asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
    materials: [{ pbrMetallicRoughness: { baseColorFactor: [0.62, 0.74, 0.9, 1], metallicFactor: 0.2, roughnessFactor: 0.5 } }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1 }, indices: 2, material: 0 }] }],
    buffers: [{ byteLength: bin.byteLength }],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: pos.byteLength, target: 34962 },
      { buffer: 0, byteOffset: pos.byteLength, byteLength: nor.byteLength, target: 34962 },
      { buffer: 0, byteOffset: pos.byteLength + nor.byteLength, byteLength: idx.byteLength, target: 34963 },
    ],
    accessors: [
      { bufferView: 0, componentType: 5126, count: pos.length / 3, type: 'VEC3', min, max },
      { bufferView: 1, componentType: 5126, count: nor.length / 3, type: 'VEC3' },
      { bufferView: 2, componentType: 5123, count: idx.length, type: 'SCALAR' },
    ],
  });
  const text = new TextEncoder().encode(json + ' '.repeat(pad(json.length)));
  const total = 12 + 8 + text.length + 8 + bin.length;
  const out = new DataView(new ArrayBuffer(total));
  out.setUint32(0, 0x46546c67, true); out.setUint32(4, 2, true); out.setUint32(8, total, true);
  out.setUint32(12, text.length, true); out.setUint32(16, 0x4e4f534a, true);
  new Uint8Array(out.buffer).set(text, 20);
  const at = 20 + text.length;
  out.setUint32(at, bin.length, true); out.setUint32(at + 4, 0x004e4942, true);
  new Uint8Array(out.buffer).set(bin, at + 8);
  return out.buffer;
}
