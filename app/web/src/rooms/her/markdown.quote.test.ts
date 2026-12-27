import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parse } from './markdown.ts';

test('quotes nest only so deep, so a long run of markers cannot overflow the stack', () => {
  let blocks = parse(`${'>'.repeat(50000)} a`);
  let depth = 0;
  while (blocks[0]?.kind === 'quote') { blocks = blocks[0].blocks; depth += 1; }
  assert.equal(depth, 8);
  assert.equal(blocks[0]?.kind, 'p');
});
