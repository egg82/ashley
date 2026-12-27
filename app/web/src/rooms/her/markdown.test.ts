import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parse, type Block, type Inline } from './markdown.ts';

const first = (s: string): Block => parse(s)[0]!;
const kids = (s: string): Inline[] => {
  const b = first(s);
  assert.equal(b.kind, 'p');
  return b.kind === 'p' ? b.children : [];
};

test("a link goes only to a web address or a room's own path; anything else is only its label", () => {
  const label: Inline[] = [{ kind: 'text', value: 'x' }];
  assert.deepEqual(kids('[x](https://a.test/p)'), [{ kind: 'link', href: 'https://a.test/p', app: false, children: label }]);
  for (const path of ['/', '/workshop', '/workshop/12', '/household', '/devices', '/connections']) {
    assert.deepEqual(kids(`[x](${path})`), [{ kind: 'link', href: path, app: true, children: label }]);
  }
  for (const target of ['javascript:alert(1)', '/admin', '/workshop/12/../../api/me', '/workshop/x', '/api/benches', '//evil.test/workshop', '/memory', '/memory?x=1']) {
    assert.deepEqual(kids(`[x](${target})`), label, target);
  }
});

test('raw HTML is text', () => {
  assert.deepEqual(kids('<script>alert(1)</script>'), [{ kind: 'text', value: '<script>alert(1)</script>' }]);
});
