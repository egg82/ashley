// Bundles the pieces gallery (main.tsx), its page and the files its samples name into <outdir>, apart from the app's own
// build. Usage: node harness/pieces/build.mjs <outdir>; then serve <outdir> and open /.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildHarness } from '../page.mjs';
import { FILES } from './files.mjs';

await buildHarness('harness/pieces/main.tsx', 'Pieces gallery');
const at = join(process.argv[2], 'files');
mkdirSync(at);
for (const [name, bytes] of Object.entries(FILES)) writeFileSync(join(at, name), bytes);
