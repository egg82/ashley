// Bundles the face harness (main.tsx) and its page into <outdir>, apart from the app's own build, and puts the face's
// files where the page loads them: the prototype's head (`face-glass.json`, a base64 GLB) as `face/v1/face.glb`, its
// strands (`hair-strands-glass-bob.json`) packed as `face/v1/hair.bin`, and a captured voice alignment
// (`clip-alignment.json`) as `clip.json`. None of them is in the repo.
// Usage: node harness/face/build.mjs <outdir> <prototype dir>; then serve <outdir> and open / (see main.tsx for the query).
import { mkdirSync, readFileSync, writeFileSync, copyFileSync } from 'node:fs';
import { join } from 'node:path';
import { packStrands } from '../../src/components/face/strandFile.ts';
import { buildHarness } from '../page.mjs';

const [outdir, proto] = process.argv.slice(2);
if (!outdir || !proto) throw new Error('usage: node harness/face/build.mjs <outdir> <prototype dir>');
await buildHarness('harness/face/main.tsx', 'Face harness');
const assets = join(outdir, 'face', 'v1');
mkdirSync(assets, { recursive: true });
const head = JSON.parse(readFileSync(join(proto, 'face-glass.json'), 'utf8'));
writeFileSync(join(assets, 'face.glb'), Buffer.from(head.glb_base64, 'base64'));
const hair = JSON.parse(readFileSync(join(proto, 'hair-strands-glass-bob.json'), 'utf8'));
writeFileSync(join(assets, 'hair.bin'), Buffer.from(packStrands(hair.strands)));
copyFileSync(join(proto, 'clip-alignment.json'), join(outdir, 'clip.json'));
console.log(`face assets into ${assets}/`);
