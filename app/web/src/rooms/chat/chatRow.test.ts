import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';
import type { ChatSummary } from '../../api/types';

const out = await build({ entryPoints: [fileURLToPath(new URL('./chatRow.ts', import.meta.url))], bundle: true, write: false, format: 'esm', platform: 'node' });
const { lastLine } = await import(`data:text/javascript,${encodeURIComponent(out.outputFiles[0]!.text)}`) as typeof import('./chatRow');

const chat = (over: Partial<ChatSummary>): ChatSummary => ({
  id: 1, title: 'Shed', bench_id: 2, created_at: '2026-12-20T09:00:00', last_active_at: '2026-12-20T10:30:00', last_line: null, results: 0, ...over,
});
const said = (said_by: 'person' | 'ashley' | 'other', text: string) => lastLine(chat({ last_line: { said_by, text } }));

test("only the person's own line is theirs, and what people typed stays literal", () => {
  assert.equal(said('person', 'is **this** ok\nfor 2 * 3'), 'You: is **this** ok for 2 * 3');
  assert.equal(said('other', 'dinner *now*'), 'dinner *now*');
  assert.equal(lastLine(chat({})), null);
});
