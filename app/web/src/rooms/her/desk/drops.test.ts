import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PASTE_MIN } from '../limit.ts';
import { classifyDrop, FILES_WORDS, wordsFor } from './drops.ts';

test('a drop is files first, whatever text came with them, then a line, a chip when it is long, or nothing', () => {
  assert.equal(classifyDrop('photo.jpg', 1), 'files');
  assert.equal(classifyDrop('https://example.com/a', 0), 'line');
  assert.equal(classifyDrop('x'.repeat(PASTE_MIN + 1), 0), 'chip');
  assert.equal(classifyDrop('   ', 0), 'none');
});

test('files go with what was typed, or a line of their own', () => {
  assert.equal(wordsFor('  what is this  '), 'what is this');
  assert.equal(wordsFor(' '), FILES_WORDS);
});
