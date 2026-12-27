import assert from 'node:assert/strict';
import { test } from 'node:test';
import { configFor } from './draw.ts';

test('the config is the strict level, with no HTML labels and no error diagram drawn into the page', () => {
  const c = configFor({});
  assert.equal(c.securityLevel, 'strict');
  assert.equal(c.htmlLabels, false);
  assert.deepEqual(c.flowchart, { htmlLabels: false });
  assert.equal(c.suppressErrorRendering, true);
  assert.equal(c.startOnLoad, false);
});
