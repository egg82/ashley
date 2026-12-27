import assert from 'node:assert/strict';
import { test } from 'node:test';
import { stopsOf, yAxis } from './chart.ts';
import type { ChartData } from './chart.ts';

const chart = (extra: Partial<ChartData> = {}): ChartData => ({
  type: 'line', x: { type: 'category', label: 'Board', unit: '' }, y: { label: 'Load', unit: 'kg' },
  series: [{ name: 'Willow', points: [['oak', 12], ['pine', null]] }, { name: 'Ben', points: [['pine', 7]] }], ...extra,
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
