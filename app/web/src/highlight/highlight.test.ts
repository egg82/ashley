import assert from 'node:assert/strict';
import { test } from 'node:test';
import { highlightCode } from './highlight.ts';

test('the code is escaped, so markup in it is text', async () => {
  const html = await highlightCode('x = "<script>alert(1)</script>" # <b>', 'python');
  assert.ok(html && !html.includes('<script>') && !html.includes('<b>'));
  assert.ok(html.includes('&lt;script&gt;'));
});
