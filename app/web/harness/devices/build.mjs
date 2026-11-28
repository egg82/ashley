// Bundles the Devices room harness (main.tsx) and its page into <outdir>, apart from the app's own build.
// Usage: node harness/devices/build.mjs <outdir>; then serve <outdir> and open /?as=admin or /?as=member.
import { buildHarness } from '../page.mjs';

await buildHarness('harness/devices/main.tsx', 'Devices harness');
