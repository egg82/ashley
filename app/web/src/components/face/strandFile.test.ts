import assert from 'node:assert/strict';
import { test } from 'node:test';
import { packStrands, readStrands } from './strandFile.ts';

const STRANDS = [
  [[0.01, 0.14, -0.02], [0.02, 0.13, -0.03], [0.03, 0.1, -0.05]],
  [[-0.01, 0.15, -0.01], [-0.02, 0.12, -0.02], [-0.04, 0.09, -0.04]],
];

test('strands packed to the binary file read back as the same points', () => {
  const read = readStrands(packStrands(STRANDS));
  assert.equal(read.count, 2);
  assert.equal(read.points, 3);
  assert.equal(read.xyz.length, 2 * 3 * 3);
  STRANDS.flat(2).forEach((v, i) => assert.ok(Math.abs(read.xyz[i]! - v) < 1e-6, `value ${i}`));
});

test('a truncated file is refused rather than drawn as part of a head', () => {
  const bytes = packStrands(STRANDS);
  assert.throws(() => readStrands(bytes.slice(0, bytes.byteLength - 4)), /strand file/);
  assert.throws(() => readStrands(new ArrayBuffer(4)), /strand file/);
});

test('strands of different lengths are refused when packing', () => {
  assert.throws(() => packStrands([STRANDS[0]!, STRANDS[1]!.slice(0, 2)]), /same number of points/);
});
