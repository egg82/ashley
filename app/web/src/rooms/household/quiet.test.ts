import assert from 'node:assert/strict';
import { test } from 'node:test';
import { dialArc, hourLabel, quietSentence, windowLine } from './quietLine.ts';

test('an hour is written as the household writes the clock', () => {
  assert.equal(hourLabel(7, '24h'), '07:00');
  assert.equal(hourLabel(0, '12h'), '12 AM');
  assert.equal(hourLabel(12, '12h'), '12 PM');
  assert.equal(hourLabel(22, '12h'), '10 PM');
});

test('a window reads as its two hours and the zone it is in', () => {
  assert.equal(windowLine({ start: 22, end: 7, timezone: 'America/Denver' }, '12h'), '10 PM to 7 AM (America/Denver)');
});

test('her sentence names the window in the household clock, and says answers still come', () => {
  assert.equal(quietSentence({ start: 22, end: 7, timezone: 'America/Denver' }, '12h'), '10 pm to 7 am, I keep to myself. Answers still come.');
  assert.equal(quietSentence({ start: 22, end: 7, timezone: 'America/Denver' }, '24h'), '22:00 to 07:00, I keep to myself. Answers still come.');
  assert.equal(quietSentence(null, '12h'), 'No quiet hours. I may speak up at any hour.');
});

test('the dial arc runs clockwise from the start hour to the end hour, the long way round past noon', () => {
  const short = dialArc(0, 6, 100, 80);
  const long = dialArc(22, 7, 100, 80);
  assert.match(short, /^M100 20 A80 80 0 0 1 180 100$/);
  assert.match(long, / A80 80 0 1 1 /);
});
