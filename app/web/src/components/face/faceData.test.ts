import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FACE, FACE_VISEMES, GESTURES, MOODS, REST_POSES, missingRows, type FaceData } from './faceData.ts';

test('every mood, viseme, rest pose and gesture has its row in face.json', () => {
  assert.deepEqual(missingRows(FACE), []);
});

test('a dropped row is reported by name', () => {
  const moods = { ...FACE.moods } as Partial<FaceData['moods']>;
  delete moods.surprised;
  const visemes = { ...FACE.visemes } as Partial<FaceData['visemes']>;
  delete visemes.mbp;
  const broken = { ...FACE, moods, visemes } as FaceData;
  assert.deepEqual(missingRows(broken).sort(), ['moods.surprised', 'visemes.mbp']);
});

test('the closed lists are the ones the fit pass names', () => {
  assert.deepEqual([...MOODS], ['neutral', 'happy', 'amused', 'thinking', 'confused', 'concerned', 'surprised']);
  assert.deepEqual([...GESTURES], ['nod', 'tilt', 'shake']);
  assert.deepEqual([...FACE_VISEMES], ['aa', 'ee', 'oh', 'oo', 'fv', 'mbp', 'consonant', 'rest']);
  assert.deepEqual([...REST_POSES], ['idle', 'listening', 'thinking', 'speaking']);
});

test('moods play at about half, pose and gaze at about 0.6', () => {
  assert.equal(FACE.expression.mood, 0.5);
  assert.equal(FACE.expression.pose, 0.6);
  assert.equal(FACE.expression.gaze, 0.6);
});

test('an open vowel opens the jaw near 0.45 and keeps the lower lip up with a little mouthClose', () => {
  const aa = FACE.visemes.aa;
  assert.ok(Math.abs((aa.jawOpen ?? 0) - 0.45) < 0.03);
  assert.ok((aa.mouthClose ?? 0) > 0 && (aa.mouthClose ?? 0) < (aa.jawOpen ?? 0));
});

test('rounded sounds lean on mouthPucker more than mouthFunnel', () => {
  for (const v of ['oh', 'oo'] as const) {
    const t = FACE.visemes[v];
    assert.ok((t.mouthPucker ?? 0) > (t.mouthFunnel ?? 0), v);
  }
});

test('every mood that smiles takes some width back with mouthPucker', () => {
  for (const m of MOODS) {
    const w = FACE.moods[m].w;
    const smiles = Object.keys(w).some((k) => k.startsWith('mouthSmile') && (w[k] ?? 0) > 0);
    if (smiles) assert.ok((w.mouthPucker ?? 0) > 0, m);
  }
});

test('the nod and the shake take the fit pass durations', () => {
  assert.equal(FACE.gestures.nod.ms, 700);
  assert.equal(FACE.gestures.shake.ms, 800);
});
