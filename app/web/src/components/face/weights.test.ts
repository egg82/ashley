import assert from 'node:assert/strict';
import { test } from 'node:test';
import { FACE } from './faceData.ts';
import { RIG_NAMES } from './rigNamesFixture.ts';
import { blend, compileRig, indexer, toVector, type Mix } from './weights.ts';

const at = (name: string) => RIG_NAMES.indexOf(name as (typeof RIG_NAMES)[number]);
const near = (a: number, b: number, eps = 1e-6) => Math.abs(a - b) < eps;

test('a bare name sets both sides, a _L or _R name one side, and an unknown name nothing', () => {
  const idx = indexer(RIG_NAMES);
  assert.deepEqual(idx('mouthSmile'), [at('mouthSmileLeft'), at('mouthSmileRight')]);
  assert.deepEqual(idx('mouthSmile_L'), [at('mouthSmileLeft')]);
  assert.deepEqual(idx('browInnerUp'), [at('browInnerUp')]);
  assert.deepEqual(idx('shoulderShrug'), []);
});

test('a table becomes one weight per morph', () => {
  const v = toVector(RIG_NAMES, { jawOpen: 0.4, eyeSquint_R: 0.2 });
  assert.equal(v.length, RIG_NAMES.length);
  assert.ok(near(v[at('jawOpen')]!, 0.4));
  assert.ok(near(v[at('eyeSquintRight')]!, 0.2));
  assert.equal(v[at('eyeSquintLeft')], 0);
});

test('moods are scaled to half, their head pose and gaze to 0.6', () => {
  const rig = compileRig(RIG_NAMES);
  const thinking = rig.moods.thinking;
  assert.ok(near(thinking.w[at('browInnerUp')]!, FACE.moods.thinking.w.browInnerUp! * 0.5));
  assert.ok(near(thinking.yaw, FACE.moods.thinking.head!.yaw! * 0.6));
  assert.ok(near(thinking.gx, FACE.moods.thinking.gaze!.x! * 0.6));
});

function mix(rig: ReturnType<typeof compileRig>, over: Partial<Mix>): Mix {
  const n = rig.names.length;
  return { lip: new Float32Array(n), expr: new Float32Array(n), talk: 0, blink: 0, gx: 0, gy: 0, ...over };
}

test('mouthClose never exceeds jawOpen, so a closed jaw cannot lift the lower lip through the upper', () => {
  const rig = compileRig(RIG_NAMES);
  const out = blend(rig, mix(rig, { lip: Float32Array.from(rig.visemes.mbp) }), new Float32Array(rig.names.length));
  assert.ok(out[at('mouthClose')]! <= out[at('jawOpen')]!);
  const open = blend(rig, mix(rig, { lip: Float32Array.from(rig.visemes.aa) }), new Float32Array(rig.names.length));
  assert.ok(open[at('mouthClose')]! > 0);
  assert.ok(open[at('mouthClose')]! <= open[at('jawOpen')]!);
});

test("a mood's mouth gives way to speech while she talks, and its brows do not", () => {
  const rig = compileRig(RIG_NAMES);
  const expr = Float32Array.from(rig.moods.happy.w);
  const quiet = blend(rig, mix(rig, { expr, talk: 0 }), new Float32Array(rig.names.length));
  const talking = blend(rig, mix(rig, { expr, talk: 1 }), new Float32Array(rig.names.length));
  const pucker = at('mouthPucker');
  assert.ok(near(talking[pucker]!, (expr[pucker]! + rig.rest[pucker]!) * FACE.moodMouthWhileTalking, 1e-5));
  assert.ok(talking[pucker]! < quiet[pucker]!);
  assert.ok(near(talking[at('cheekSquintLeft')]!, quiet[at('cheekSquintLeft')]!));
});

test('weights cap at 1, a blink closes both lids, and gaze turns both eyes the same way', () => {
  const rig = compileRig(RIG_NAMES);
  const lip = new Float32Array(rig.names.length).fill(0.9);
  const expr = new Float32Array(rig.names.length).fill(0.9);
  const out = blend(rig, mix(rig, { lip, expr, blink: 1, gx: 0.5, gy: -0.3 }), new Float32Array(rig.names.length));
  assert.ok(out.every((w) => w <= 1));
  assert.equal(out[at('eyeBlinkLeft')], 1);
  assert.equal(out[at('eyeBlinkRight')], 1);
  const calm = blend(rig, mix(rig, { gx: 0.5, gy: -0.3 }), new Float32Array(rig.names.length));
  assert.ok(near(calm[at('eyeLookOutLeft')]!, 0.5) && near(calm[at('eyeLookInRight')]!, 0.5));
  assert.equal(calm[at('eyeLookInLeft')], 0);
  assert.ok(near(calm[at('eyeLookDownLeft')]!, 0.3) && near(calm[at('eyeLookDownRight')]!, 0.3));
});

test('at rest she keeps the half-smile and lids a little down over the iris', () => {
  const rig = compileRig(RIG_NAMES);
  const out = blend(rig, mix(rig, {}), new Float32Array(rig.names.length));
  assert.ok(out[at('mouthSmileLeft')]! > out[at('mouthSmileRight')]!);
  assert.ok(out[at('eyeBlinkLeft')]! > 0 && out[at('eyeBlinkLeft')]! < 0.2);
});
