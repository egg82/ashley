import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type { ChatSummary } from '../../api/types';

const out = await build({ entryPoints: [fileURLToPath(new URL('./chatRow.ts', import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node' });
const { lastLine, rowMeta } = await import(`data:text/javascript,${encodeURIComponent(out.outputFiles[0]!.text)}`) as typeof import('./chatRow');

const chat = (over: Partial<ChatSummary>): ChatSummary => ({
  id: 1, title: 'Shed', bench_id: 2, created_at: '2026-12-20T09:00:00', last_active_at: '2026-12-20T10:30:00', last_line: null, results: 0, ...over,
});
const said = (said_by: 'person' | 'ashley' | 'other', text: string) => lastLine(chat({ last_line: { said_by, text } }));

test('her line reads without its Markdown, on one line', () => {
  assert.equal(said('ashley', '## Drop\n\nNow **0.72 mm** at `45 kg`, see [the notes](https://example.org/n).\n\n- rib\n- plate'),
    'Drop Now 0.72 mm at 45 kg, see the notes. rib plate');
});

test("only the person's own line is theirs, and what people typed stays literal", () => {
  assert.equal(said('person', 'is **this** ok\nfor 2 * 3'), 'You: is **this** ok for 2 * 3');
  assert.equal(said('other', 'dinner *now*'), 'dinner *now*');
  assert.equal(lastLine(chat({})), null);
});

test('the results are counted before the time, and left out when none or not counted', () => {
  const now = new Date('2026-12-21T12:00:00');
  const time = rowMeta(chat({ results: 0 }), now);
  assert.match(time, /^Yesterday 10:30/);
  assert.equal(rowMeta(chat({ results: null }), now), time);
  assert.equal(rowMeta(chat({ results: 1 }), now), `1 result · ${time}`);
  assert.equal(rowMeta(chat({ results: 5 }), now), `5 results · ${time}`);
});
