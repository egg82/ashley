import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { CaptureChannel, CaptureShown } from '../../../api/captures.ts';
import { apartText, closest, longText, readingAt, shortest, snapped, timeAxis, wholeOf, whenText, zoomed } from './capture.ts';
import { asker, SETTLE_MS } from './captureAsk.ts';
import { across, logicShape, valueShape } from './captureShape.ts';

const channel = (extra: Partial<CaptureChannel>): CaptureChannel => ({
  name: 'D0', label: null, sort: 'logic', unit: null, unit_given: false, stepped: false, change_count: 0, narrowest: null, lowest: null,
  highest: null, missing: 0, level_before: null, before: null, after: null, edges: [], spreads: [], ...extra,
});
/** `tests/capture_files/glitch.vcd` as the server answers it: one nanosecond high in a second of quiet. */
const AT = 0.123456789, WIDTH = 1e-9;
const RESET = channel({ level_before: '0', change_count: 2, narrowest: { at_time: AT, width: WIDTH }, edges: [{ first_at: AT, last_at: AT + WIDTH, count: 2, level_after: '0' }] });
const GLITCH: CaptureShown = { state: 'shown', made_as: 'vcd', time_unit: 's', time_given: false, span_start: 0, span_end: 1, window_start: 0, window_end: 1, left_out: 0, channels: [RESET] };

test('a glitch is a stroke the height of its row at every zoom that holds it', () => {
  const whole = wholeOf(GLITCH);
  let view = whole;
  for (let i = 0; i < 40; i++) {
    const x = across(view, 90, 240);
    const { steep } = logicShape(RESET, whole, x, 10, 40);
    const at = Number(/^M([\d.]+) 10V40/.exec(steep)?.[1]);
    assert.ok(at >= 90 && at <= 330, `${i}: ${steep}`);
    view = zoomed(view, 0.5, AT, whole, closest(GLITCH));
  }
  assert.ok(view.end - view.start < WIDTH, 'the zoom reaches inside the pulse');
});

test('a level not known yet is not drawn, and unknown and undriven are drawn apart from 0 and 1', () => {
  const x = across({ start: 0, end: 10 }, 0, 100);
  const c = channel({ edges: [{ first_at: 4, last_at: 4, count: 0, level_after: 'x' }, { first_at: 6, last_at: 6, count: 1, level_after: 'z' }, { first_at: 8, last_at: 8, count: 1, level_after: '1' }] });
  assert.deepEqual(logicShape(c, { start: 0, end: 10 }, x, 0, 20), { line: 'M80 0H100', loose: 'M60 10H80', unsure: 'M40 0H60V20H40Z', steep: 'M60 0V20M80 0V20', busy: '' });
  assert.deepEqual([2, 5, 7, 9].map((t) => readingAt(c, t, { start: 0, end: 10 })), ['not known yet', 'unknown', 'undriven', '1']);
});

test('a reading is rounded to what its channel covers, not told with the digits of noise', () => {
  const spread = (at_time: number, lowest: number, highest: number) => ({ at_time, lowest, highest, first_value: lowest, last_value: highest });
  const c = channel({ sort: 'value', unit: 'V', lowest: -10, highest: 10, spreads: [spread(1, -1.71451e-14, -1.71451e-14), spread(2, 1.61314159, 1.63456789)] });
  assert.deepEqual([1, 2].map((t) => readingAt(c, t, { start: 0, end: 10 })), ['0 V', '1.613 to 1.635 V']);
  const flat = channel({ sort: 'value', unit: 'V', lowest: 3.123456, highest: 3.123456, spreads: [spread(1, 3.123456, 3.123456)] });
  assert.equal(readingAt(flat, 1, { start: 0, end: 10 }), '3.123456 V');
});

test('a missing sample breaks the line and is marked, and a spike reaches its height', () => {
  const x = across({ start: 0, end: 10 }, 0, 100);
  const one = (at_time: number, v: number | null) => ({ at_time, lowest: v, highest: v, first_value: v, last_value: v });
  const c = channel({ sort: 'value', spreads: [one(0, 1), one(2, null), one(4, 1), { at_time: 6, lowest: 1, highest: 9, first_value: 1, last_value: 1 }] });
  const s = valueShape(c, { start: 0, end: 10 }, x, (v) => 100 - v * 10, 0, 100);
  assert.equal(s.line, 'M40 90L60 90');
  assert.equal(s.gaps, 'M0 0H20V100H0ZM20 0H40V100H20Z');
  assert.ok(s.tall.includes('M60 90V10'));
});

test('times keep the unit the file states, and have none when it states none', () => {
  assert.deepEqual([longText(1e-9, 's'), whenText(0.0002, 's'), longText(1, 'samples'), whenText(12, 'samples'), longText(200, null)], ['1 ns', '200 µs', '1 sample', 'sample 12', '200']);
  assert.equal(apartText(AT, AT + WIDTH, 's'), '1 ns');
  assert.equal(timeAxis({ start: 0, end: 200 }, null, 4).name, 'Time, unit not given');
  const near = timeAxis({ start: AT - 2e-9, end: AT + 3e-9 }, 's', 4);
  assert.match(near.name, /^Time \(ns\), counted from 123\.45678/);
  assert.equal(new Set(near.ticks.map((t) => t.text)).size, near.ticks.length);
});

test('a cursor rests on the change near it and nowhere else', () => {
  assert.equal(snapped(RESET, AT + 0.001, 0.002), AT + WIDTH);
  assert.equal(snapped(RESET, 0.5, 0.002), 0.5);
  assert.deepEqual(shortest([channel({}), RESET]), { index: 1, at: AT, width: WIDTH });
});

test('a window is asked for once it settles, one at a time, the newest last', async () => {
  const asked: (number | undefined)[] = [];
  const answers: (() => void)[] = [];
  const told: boolean[] = [];
  const asks = asker((w) => { asked.push(w?.start); return new Promise<string>((done) => answers.push(() => done('ok'))); }, (_, more) => told.push(more));
  const rest = () => new Promise((done) => setTimeout(done, SETTLE_MS + 60));
  for (const start of [1, 2, 3]) {
    asks.want({ start, end: 9 });
    await new Promise((done) => setTimeout(done, 40));
  }
  await rest();
  assert.deepEqual(asked, [3]);
  asks.want({ start: 4, end: 9 });
  await rest();
  asks.want({ start: 5, end: 9 });
  await rest();
  assert.deepEqual(asked, [3], 'nothing is asked while one is being answered');
  answers[0]!();
  await rest();
  assert.deepEqual([asked, told], [[3, 5], [true]]);
  asks.stop();
});
