// The face's two files, fetched once per page from a base URL that names their version (a new look is a new path, so
// the server can mark them immutable): `face.glb`, the head, and `hair.bin`, the strands (`strandFile.ts`).
import { readStrands, type Strands } from './strandFile';

export interface FaceAssets {
  glb: ArrayBuffer;
  strands: Strands;
}

const loaded = new Map<string, Promise<FaceAssets>>();

async function fetchBytes(url: string): Promise<ArrayBuffer> {
  const res = await fetch(url, { cache: 'force-cache' });
  if (!res.ok) throw new Error(`face asset ${res.status}`);
  return res.arrayBuffer();
}

async function fetchAssets(base: string): Promise<FaceAssets> {
  const [glb, hair] = await Promise.all([fetchBytes(`${base}face.glb`), fetchBytes(`${base}hair.bin`)]);
  return { glb, strands: readStrands(hair) };
}

/** The assets under `base` (ending in `/`). A failed fetch is forgotten, so a later mount tries again. */
export function faceAssets(base: string): Promise<FaceAssets> {
  let p = loaded.get(base);
  if (!p) {
    p = fetchAssets(base);
    loaded.set(base, p);
    p.catch(() => loaded.delete(base));
  }
  return p;
}
