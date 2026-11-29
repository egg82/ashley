import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FACE } from './faceData.ts';
import type { FaceInput } from './input.ts';
import { FaceMotion } from './motion.ts';
import { RIG_NAMES } from './rigNamesFixture.ts';
import { compileRig } from './weights.ts';

const at = (name: string) => RIG_NAMES.indexOf(name as (typeof RIG_NAMES)[number]);
const DT = 1 / 60;
const BASE: FaceInput = { visible: true, pose: 'idle', viseme: null, mood: null, gesture: null, gaze: { x: 0, y: 0 }, reduced: false };

/** A repeatable stand-in for Math.random, so blinks and glances land the same every run. */
function seeded(seed = 7): () => number {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646;
}

function run(motion: FaceMotion, input: FaceInput, seconds: number, each?: (w: Float32Array) => void) {
  let last = motion.step(input, DT);
  for (let t = DT; t < seconds; t += DT) {
    last = motion.step(input, DT);
    each?.(last.weights);
  }
  return last;
}

test('an open vowel held while speaking opens the jaw to about 0.45', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const f = run(m, { ...BASE, pose: 'speaking', viseme: 'aa' }, 0.6);
  assert.ok(Math.abs(f.weights[at('jawOpen')]! - 0.45) < 0.03, String(f.weights[at('jawOpen')]));
});

test('mouthClose stays at or under jawOpen through every frame of a run of shapes', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const shapes = ['mbp', 'aa', 'mbp', 'oo', 'rest', 'fv', 'mbp', 'ee', 'consonant', 'mbp'] as const;
  for (const viseme of shapes) {
    run(m, { ...BASE, pose: 'speaking', viseme, mood: 'thinking' }, 0.07, (w) => {
      assert.ok(w[at('mouthClose')]! <= w[at('jawOpen')]! + 1e-7, viseme);
    });
  }
});

test('when the voice stops the mouth settles back to rest', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  run(m, { ...BASE, pose: 'speaking', viseme: 'aa' }, 0.3);
  const f = run(m, BASE, 1);
  assert.ok(f.weights[at('jawOpen')]! < 0.01);
});

test('a mood is reached after its fade and holds', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const rig = compileRig(RIG_NAMES);
  const f = run(m, { ...BASE, mood: 'surprised' }, FACE.moodFadeS + 0.1);
  const i = at('browOuterUpLeft');
  assert.ok(Math.abs(f.weights[i]! - (rig.moods.surprised.w[i]! + rig.rest[i]!)) < 1e-4);
});

test('with no mood, the rest pose of her state shows: thinking looks like the thinking mood', () => {
  const rig = compileRig(RIG_NAMES);
  const a = run(new FaceMotion(rig, seeded()), { ...BASE, pose: 'thinking', reduced: true }, 1);
  const b = run(new FaceMotion(rig, seeded()), { ...BASE, mood: 'thinking', reduced: true }, 1);
  assert.ok(Math.abs(a.weights[at('browInnerUp')]! - b.weights[at('browInnerUp')]!) < 1e-6);
  assert.ok(Math.abs(a.head.yaw - b.head.yaw) < 1e-6);
});

test('under reduced motion the head holds still: no sway, no tween, and gestures do not play', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const input: FaceInput = { ...BASE, reduced: true, gesture: { kind: 'shake', seq: 1 } };
  const heads: number[] = [];
  for (let t = 0; t < 2; t += DT) heads.push(m.step(input, DT).head.yaw);
  assert.ok(heads.every((y) => y === 0), 'yaw moved');
  const turned = m.step({ ...input, gaze: { x: 1, y: 0 } }, DT).head.yaw;
  assert.ok(Math.abs(turned - FACE.look.yaw * FACE.expression.pose) < 1e-9, 'turns at once, with no tween');
});

test('under reduced motion the mouth still follows her speech', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const f = run(m, { ...BASE, reduced: true, pose: 'speaking', viseme: 'aa' }, 0.6);
  assert.ok(f.weights[at('jawOpen')]! > 0.4);
});

test('in full motion the head drifts a little at rest', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const yaws: number[] = [];
  for (let t = 0; t < 3; t += DT) yaws.push(m.step(BASE, DT).head.yaw);
  assert.ok(Math.max(...yaws) - Math.min(...yaws) > 0.01);
  assert.ok(yaws.every((y) => Math.abs(y) < 0.15));
});

test('a nod plays once per new seq, for its duration, and then stops', () => {
  const rig = compileRig(RIG_NAMES);
  const plain = new FaceMotion(rig, seeded());
  const nodding = new FaceMotion(rig, seeded());
  const gap = (seq: number, seconds: number) => {
    let most = 0;
    for (let t = 0; t < seconds; t += DT) {
      const a = plain.step(BASE, DT).head.pitch;
      const b = nodding.step({ ...BASE, gesture: { kind: 'nod', seq } }, DT).head.pitch;
      most = Math.max(most, Math.abs(a - b));
    }
    return most;
  };
  assert.ok(gap(4, FACE.gestures.nod.ms / 1000) > 0.05, 'the nod moved the head');
  gap(4, 0.5);
  assert.ok(gap(4, 1) < 1e-6, 'the same seq does not replay');
  assert.ok(gap(5, FACE.gestures.nod.ms / 1000) > 0.05, 'a new seq plays again');
});

test('gaze turns the head and the eyes toward where she looks, at 0.6', () => {
  const m = new FaceMotion(compileRig(RIG_NAMES), seeded());
  const f = run(m, { ...BASE, reduced: true, gaze: { x: 1, y: 0 } }, 0.5);
  assert.ok(f.head.yaw > 0);
  assert.ok(Math.abs(f.weights[at('eyeLookOutLeft')]! - FACE.expression.gaze) < 1e-6);
});
