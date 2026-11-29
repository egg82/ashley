// Bundles the spend harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/spend/build.mjs <outdir>; then serve <outdir> and open /.
import { buildHarness } from '../page.mjs';

await buildHarness('harness/spend/main.tsx', 'Spend harness');
