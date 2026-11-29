import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import type { VoiceSpan } from '../api/types.ts';
import { charAt, VISEME_CHARS, visemeAt, visemeOf } from './visemes.ts';

// The spans the page would hold for the captured ElevenLabs response, which needed no respelling: one per character,
// offset by its place in the whole text, timed as the provider timed it.
interface Alignment { characters: string[]; character_start_times_seconds: number[]; character_end_times_seconds: number[] }
const captured = readFileSync(fileURLToPath(new URL('../../../tests/fixtures/elevenlabs_with_timestamps.jsonl', import.meta.url)), 'utf8')
  .split('\n').filter((line) => line !== '')
  .map((line) => (JSON.parse(line) as { alignment: Alignment | null }).alignment)
  .filter((a): a is Alignment => a !== null);
const chars = captured.flatMap((a) => a.characters);
const spans: VoiceSpan[] = captured.flatMap((a) => a.characters.map((_, i) => ({ start: 0, end: 0, from_s: a.character_start_times_seconds[i]!, to_s: a.character_end_times_seconds[i]! })))
  .map((span, i) => ({ ...span, start: i, end: i + 1 }));
const spoken = chars.join('');
const DURATION = spans[spans.length - 1]!.to_s;
const at = (needle: string) => spans[spoken.indexOf(needle)]!;

test('the fixture gives spans over the whole text, in order', () => {
  assert.equal(spoken, 'The kettle is on, and the porch light is off.');
  assert.equal(spans.length, chars.length);
  assert.ok(spans.every((s, i) => i === 0 || s.from_s >= spans[i - 1]!.from_s));
});

test('the character sounding at a time gives its own shape', () => {
  const cases: [string, ReturnType<typeof visemeOf>][] = [['porch', 'mbp'], ['off', 'oh'], ['kettle', 'consonant'], ['is on', 'ee'], [' and', 'rest'], ['and', 'aa']];
  for (const [needle, shape] of cases) {
    const s = at(needle);
    assert.equal(visemeAt(spans, Array.from(spoken), (s.from_s + s.to_s) / 2, DURATION), shape, needle);
  }
});

test('between two spans the earlier holds, and a time before the first holds the first', () => {
  const gapped = [spans[0]!, { ...spans[1]!, from_s: 1, to_s: 1.1 }];
  assert.equal(charAt(gapped, 2, 0.5, 2), 0);
  assert.equal(charAt([{ ...spans[0]!, from_s: 0.2, to_s: 0.3 }], 1, 0.1, 2), 0);
});

test('past the last span, the characters it did not cover are spread evenly over what is left', () => {
  const first = spans.filter((s) => s.start < 17);
  const covered = 17;
  assert.equal(charAt(first, chars.length, first[16]!.to_s - 0.001, DURATION), 16);
  assert.equal(charAt(first, chars.length, first[16]!.to_s, DURATION), covered);
  assert.equal(charAt(first, chars.length, DURATION, DURATION), chars.length - 1);
  const mid = charAt(first, chars.length, (first[16]!.to_s + DURATION) / 2, DURATION)!;
  assert.ok(Math.abs(mid - (covered + chars.length - 1) / 2) <= 1, `${mid}`);
});

test('with no spans the whole text is paced evenly over the duration, and with no duration there is nothing to say', () => {
  assert.equal(charAt([], 10, 0, 5), 0);
  assert.equal(charAt([], 10, 2.5, 5), 5);
  assert.equal(charAt([], 10, 5, 5), 9);
  assert.equal(charAt([], 10, 1, Number.NaN), null);
  assert.equal(charAt([], 10, 1, Number.POSITIVE_INFINITY), null);
  assert.equal(visemeAt([], [], 1, 5), 'rest');
});

test('offsets count code points: a character outside the BMP is one', () => {
  const text = Array.from('a😀o');
  const sp: VoiceSpan[] = [0, 1, 2].map((i) => ({ start: i, end: i + 1, from_s: i, to_s: i + 1 }));
  assert.deepEqual([0.5, 1.5, 2.5].map((t) => visemeAt(sp, text, t, 3)), ['aa', 'rest', 'oh']);
});

test('every shape names characters no other shape does', () => {
  const all = Object.values(VISEME_CHARS).join('');
  assert.equal(new Set(all).size, all.length);
});
