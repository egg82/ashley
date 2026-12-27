import assert from 'node:assert/strict';
import { test } from 'node:test';
import { answered, owedAt } from './owed.ts';

const ask = (text: string) => ({ author: 'person', text }) as const;
const held = (text = 'Let me check.') => ({ author: 'ashley', text, follows: true }) as const;
const said = (text: string) => ({ author: 'ashley', text }) as const;
const unmarked = (text: string) => ({ author: 'ashley', text, follows: false }) as const;

test('owedAt is the person line still owed an answer, her held lines after it or not, and -1 when none is', () => {
  for (const [lines, at] of [
    [[], -1], [[ask('a')], 0], [[said('x'), ask('a')], 1],
    [[ask('a'), held()], 0], [[ask('a'), held('one'), held('two'), held('three')], 0], [[said('old'), ask('a'), held()], 1],
    [[ask('a'), said('done')], -1], [[ask('a'), unmarked('done')], -1], [[ask('a'), held(), said('done')], -1], [[ask('a'), held(), unmarked('done')], -1],
    [[ask('a'), held(), ask('b')], 2], [[ask('a'), held(), said('done'), ask('b'), held()], 3], [[ask('a'), said('x'), ask('b')], 2],
    [[held()], -1], [[said('hi'), held()], -1],
  ] as const) assert.equal(owedAt(lines), at, JSON.stringify(lines));
});

test('answered is true only when the lines end with her answer to that text, held lines between', () => {
  for (const [lines, text, is] of [
    [[ask('a'), said('x')], 'a', true], [[ask('a'), held(), said('x')], 'a', true], [[ask('a'), held(), held(), unmarked('x')], 'a', true],
    [[ask('a'), held()], 'a', false], [[ask('a')], 'a', false], [[], 'a', false],
    [[ask('a'), said('x')], 'b', false], [[ask('a'), said('x')], 'x', false],
    [[ask('a'), said('x'), ask('b')], 'a', false], [[ask('a'), said('x'), ask('b'), held()], 'b', false],
    [[ask('a'), said('x'), ask('b'), held(), said('y')], 'b', true], [[ask('a'), said('x'), ask('b'), said('y')], 'a', false],
  ] as const) assert.equal(answered(lines, text), is, `${text} in ${JSON.stringify(lines)}`);
});
