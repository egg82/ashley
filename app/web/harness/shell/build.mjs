// Bundles the shell harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/shell/build.mjs <outdir>; then serve <outdir> with every path answering index.html and open /board.
import { buildHarness } from '../page.mjs';

await buildHarness('harness/shell/main.tsx', 'Shell harness');
