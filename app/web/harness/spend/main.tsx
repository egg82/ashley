// The Usage room's ledger with no server behind it, for looking at the provider rows at a given window width: `fetch`
// answers the spend report from a fixture with a seven-digit token table, a media table and a filled margin. Query: `w`
// the room column's width in px, since the shell's rail narrows the room without narrowing the window. Built by
// `node harness/spend/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import { LocationProvider } from 'preact-iso';
import type { SpendTotals } from '../../src/api/types';
import { SpendRoom } from '../../src/rooms/spend/SpendRoom';
import { NONE, priced, provider, response } from '../../src/rooms/spend/fixtures';
import { person, status } from '../../src/session/session';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/devices/devices.css';
import '../../src/rooms/spend/spend.css';

const big = (calls: number, usd: number, over: Partial<SpendTotals>): SpendTotals => priced(calls, usd, over);
const anthropic = provider('anthropic', 'Anthropic', {
  'chat.reply': { month: big(1204, 38.4, { input_tokens: 1_204_331, output_tokens: 288_410, cache_read_tokens: 9_845_120, cache_write_tokens: 4_671_824 }) },
  'memory.extract': { month: big(310, 9.12, { input_tokens: 2_310_004, output_tokens: 140_220, cache_read_tokens: 0, cache_write_tokens: 1_212_900 }) },
  'vision.describe': { month: { ...NONE, calls: 4, metered_calls: 0, unpriced_calls: 4 } },
  'chat.title': { month: big(88, 3.49, { input_tokens: 41_020, output_tokens: 6_120, cache_read_tokens: 0, cache_write_tokens: 0 }) },
}, {
  balance: { state: 'unknown', quota: null, read_at: null, why: 'Anthropic does not report a remaining balance to an API key.', docs_url: 'https://docs.anthropic.com/billing' },
});
const eleven = provider('elevenlabs', 'ElevenLabs', {
  'voice.speak': { month: { ...NONE, calls: 140, metered_calls: 140, characters: 91_220, audio_ms: 5_400_000, cost_usd: 6.5 } },
});
const body = response([anthropic, eleven]);

const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'content-type': 'application/json' } });
window.fetch = (input: RequestInfo | URL) => {
  const path = typeof input === 'string' ? input : input instanceof URL ? input.pathname : new URL(input.url).pathname;
  return Promise.resolve(path === '/api/spend' ? json(body) : json({ detail: 'not in the harness' }, 404));
};

const room = Number(new URLSearchParams(location.search).get('w'));
person.value = { id: 1, name: 'Maya', household_id: 1, admin: true };
status.value = 'signed-in';

render(
  <LocationProvider>
    <section class="room on" data-room="spend" aria-label="Usage" style={room ? { right: 'auto', width: `${room}px` } : undefined}><SpendRoom /></section>
  </LocationProvider>,
  document.getElementById('app')!,
);
