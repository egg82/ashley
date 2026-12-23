import assert from 'node:assert/strict';
import { test } from 'node:test';
import { chartOf, num, numberTicks, stopsOf, timeTicks, xRange, yAxis } from './chart.ts';
import type { ChartData } from './chart.ts';

const chart = (extra: Partial<ChartData> = {}): ChartData => ({
  type: 'line', x: { type: 'category', label: 'Board', unit: '' }, y: { label: 'Load', unit: 'kg' },
  series: [{ name: 'Willow', points: [['oak', 12], ['pine', null]] }, { name: 'Ben', points: [['pine', 7]] }], ...extra,
});

test('a body that is not a chart is none', () => {
  for (const body of ['', 'xychart-beta', '{"type":"pie"}', '{"type":"line","series":[]}']) assert.equal(chartOf(body), null, body);
  assert.deepEqual(chartOf(JSON.stringify(chart())), chart());
});

test('a missing value stays missing, and a series without that x has none', () => {
  const stops = stopsOf(chart());
  assert.deepEqual(stops.map((s) => s.name), ['oak', 'pine']);
  assert.deepEqual(stops.map((s) => s.values), [[[12], []], [[null], [7]]]);
});

test('times are placed in time order, as written', () => {
  const stops = stopsOf(chart({ x: { type: 'time', label: 'Day', unit: '' }, series: [{ name: 'Alana', points: [['2030-03-02T09:30', 2], ['2030-03-01', 1]] }] }));
  assert.deepEqual(stops.map((s) => s.at), [Date.UTC(2030, 2, 1), Date.UTC(2030, 2, 2, 9, 30)]);
});

test('a bar chart starts at zero and a line chart need not', () => {
  const series: ChartData['series'] = [{ name: 'Willow', points: [['oak', 42], ['pine', 47]] }];
  assert.equal(yAxis(chart({ type: 'bar', series })).lo, 0);
  assert.equal(yAxis(chart({ series })).lo, 42);
  assert.equal(yAxis(chart({ type: 'bar', series: [{ name: 'Willow', points: [['oak', -3], ['pine', -1]] }] })).hi, 0);
});

test('one lone value gets a range around it', () => {
  const lone = chart({ x: { type: 'number', label: 'n', unit: '' }, series: [{ name: 'Ben', points: [[5, 5]] }] });
  const { lo, hi } = yAxis(lone);
  assert.ok(lo < 5 && hi > 5);
  assert.deepEqual(xRange(lone, stopsOf(lone)), [4.5, 5.5]);
});

test('number ticks are round and inside the range', () => {
  assert.deepEqual(numberTicks(0, 1, 4).map((t) => t.at), [0, 0.5, 1]);
  assert.deepEqual(numberTicks(3.8, 4.6, 4).map((t) => t.text), ['3.8', '4', '4.2', '4.4', '4.6']);
  assert.deepEqual(numberTicks(3, 97, 5).map((t) => t.at), [20, 40, 60, 80]);
});

test('time ticks stay few and inside the range, from minutes to years', () => {
  const from = Date.UTC(2030, 0, 3, 8);
  for (const days of [0.01, 1, 6, 40, 200, 900, 8000]) {
    const to = from + days * 86_400_000;
    const ticks = timeTicks(from, to, 4);
    assert.ok(ticks.length >= 1 && ticks.length <= 5, `${days} days: ${ticks.length}`);
    assert.ok(ticks.every((t) => t.at >= from && t.at <= to), `${days} days`);
  }
});

test('a unit follows its number, a currency sign goes before it, and % has no space', () => {
  assert.deepEqual([num(4.4, 'kg'), num(18, '£'), num(-3, '$'), num(40, '%'), num(7)], ['4.4 kg', '£18', '-$3', '40%', '7']);
});
