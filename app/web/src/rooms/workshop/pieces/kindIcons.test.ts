import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import type { PieceKind } from '../../../api/types';
import { iconOf } from './kindIcons.ts';

const listed = JSON.parse(readFileSync(new URL('../../../../../ashley/workshop/kinds.json', import.meta.url), 'utf8')) as Record<string, Omit<PieceKind, 'name'>>;
const kinds = Object.entries(listed).filter(([, k]) => k.family !== 'screen').map(([name, k]) => ({ name, format: k.format }));
const neutral = iconOf(undefined);

test('every kind a bench holds has an icon of its own', () => {
  assert.ok(kinds.length > 10);
  const icons = new Map<string, string>();
  for (const k of kinds) {
    const icon = iconOf(k);
    assert.notEqual(icon, neutral, `${k.name} has no icon`);
    assert.equal(icons.get(icon), undefined, `${k.name} looks like ${icons.get(icon)}`);
    icons.set(icon, k.name);
  }
});

test('an unlisted name takes its format, and an unknown format the plain tile', () => {
  const as = (name: string, format: string) => iconOf({ name, format } as PieceKind);
  assert.equal(as('sketch', 'diagram'), as('diagram', 'diagram'));
  assert.equal(as('hologram', 'light'), neutral);
});
