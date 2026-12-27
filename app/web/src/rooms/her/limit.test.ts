import assert from 'node:assert/strict';
import { test } from 'node:test';
import { charCount, limitOf, MAX_CHARS } from './limit.ts';

test('a message is measured as the server measures it, a code point each: exactly the limit may go, one past may not', () => {
  assert.equal(charCount('a\u{1F600}b'), 3);
  for (const c of ['a', '\u{1F600}']) {
    assert.equal(limitOf(c.repeat(MAX_CHARS)).over, false);
    assert.equal(limitOf(c.repeat(MAX_CHARS + 1)).over, true);
  }
});
