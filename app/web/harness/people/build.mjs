// Bundles the people harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/people/build.mjs <outdir>; then serve <outdir> and open /?as=admin.
import { buildHarness } from '../page.mjs';

await buildHarness('harness/people/main.tsx', 'People harness');
