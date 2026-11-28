// Bundles the connections-picks harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/connections/build.mjs <outdir>; then serve <outdir> and open /?who=admin.
import { buildHarness } from '../page.mjs';

await buildHarness('harness/connections/main.tsx', 'Connections picks harness');
