import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parse, type Block, type Inline } from './markdown.ts';

const t = (v: string): Inline[] => [{ kind: 'text', value: v }];
const p = (children: Inline[]): Block => ({ kind: 'p', children });
const WANTED = { todo: 'block quotes are not rendered yet' };

test('consecutive > lines are one quote whose lines get the inline formatting of a paragraph', WANTED, () => {
  assert.deepEqual(parse('> a **b**\n> c `d`\nafter'), [
    { kind: 'quote', blocks: [p([...t('a '), { kind: 'strong', children: t('b') }, { kind: 'br' }, ...t('c '), { kind: 'code', value: 'd' }])] },
    p(t('after')),
  ]);
});

test('a quote interrupts a paragraph and a blank line ends it', WANTED, () => {
  assert.deepEqual(parse('before\n> a\n\n> b'), [
    p(t('before')), { kind: 'quote', blocks: [p(t('a'))] }, { kind: 'quote', blocks: [p(t('b'))] },
  ]);
});

test('a nested quote is a quote inside the quote', WANTED, () => {
  assert.deepEqual(parse('> a\n>> b'), [
    { kind: 'quote', blocks: [p(t('a')), { kind: 'quote', blocks: [p(t('b'))] }] },
  ]);
});

test('> inside a fenced block stays literal', () => {
  assert.deepEqual(parse('```\n> not a quote\n```'), [{ kind: 'code', value: '> not a quote', language: null }]);
});

test('a > mid-sentence is not a quote', () => {
  assert.deepEqual(parse('a > b\nif x >= 3'), [p([...t('a > b'), { kind: 'br' }, ...t('if x >= 3')])]);
});
