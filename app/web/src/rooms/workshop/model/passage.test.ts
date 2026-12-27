import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { cut } from './passage.ts';

test('every passage the server located cuts back to its quote, accents and emoji before it included', () => {
  const shared = JSON.parse(readFileSync(new URL('../../../../../tests/reader_passages.json', import.meta.url), 'utf8'));
  const lines: string[] = shared.text.split('\n');
  assert.ok(shared.cases.length >= 4);
  for (const c of shared.cases) assert.equal(cut(lines[c.paragraph]!, c.start, c.end).hit, c.quote);
});
