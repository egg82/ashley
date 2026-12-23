// Bundles the look harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/look/build.mjs <outdir>; then serve <outdir> and open /?n=11.
import { copyFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildHarness } from '../page.mjs';

await buildHarness('harness/look/main.tsx', 'Look harness');
// An interactive piece's page runs in this document.
copyFileSync('src/frame/interactive-frame.html', join(process.argv[2], 'interactive-frame.html'));
// The picture `image=1`'s piece names.
writeFileSync(join(process.argv[2], 'wall.svg'), '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="300"><rect width="800" height="300" fill="#68afff"/></svg>');
