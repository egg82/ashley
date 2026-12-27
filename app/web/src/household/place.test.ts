import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parsePlace } from './place.ts';

test('the two boxes are a place, none, or why not; a blank or a word is never a zero', () => {
  const cases: [string, string, ReturnType<typeof parsePlace>][] = [
    ['', '  ', { latitude: null, longitude: null }],
    [' 51.5072 ', '-0.1276', { latitude: 51.5072, longitude: -0.1276 }],
    ['-90', '180', { latitude: -90, longitude: 180 }],
    ['51.5', '', 'incomplete'], ['', '-0.12', 'incomplete'],
    ['north', '0', 'range'], ['0', 'NaN', 'range'], ['Infinity', '0', 'range'], ['90.1', '0', 'range'], ['0', '-180.5', 'range'],
  ];
  for (const [lat, lon, wanted] of cases) assert.deepEqual(parsePlace(lat, lon), wanted, `${lat}, ${lon}`);
});
