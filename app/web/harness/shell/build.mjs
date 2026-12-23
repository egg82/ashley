// Bundles the shell harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/shell/build.mjs <outdir>; then serve <outdir> with every path answering index.html and open /board.
import { copyFileSync } from 'node:fs';
import { buildHarness } from '../page.mjs';

await buildHarness('harness/shell/main.tsx', 'Shell harness');
// An interactive piece's page runs in this document, which the server serves sealed (`ashley.web.static`).
copyFileSync('src/frame/interactive-frame.html', `${process.argv[2]}/interactive-frame.html`);
