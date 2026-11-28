import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice } from '../../api/types';
import { type EnrolState, instruction, refusal, settle, speakerName, speakersOf } from './enrolView.ts';

const device = (id: number, form: ListedDevice['form'], name = `d${id}`, place = ''): ListedDevice =>
  ({ id, form, name, place, audience: 'household', medium: 'spoken', takes_controls: false }) as ListedDevice;

const armed = (over: Partial<Extract<EnrolState, { step: 'armed' }>> = {}): EnrolState =>
  ({ step: 'armed', device: device(1, 'satellite', 'Kitchen speaker', 'kitchen'), wakes: 3, until: 1000, baseline: 2, heard: 0, ...over });

test('the picker lists only the devices that can hear', () => {
  const all = [device(1, 'satellite'), device(2, 'discord_server'), device(3, 'house'), device(4, 'other'), device(5, 'satellite')];
  assert.deepEqual(speakersOf(all).map((d) => d.id), [1, 5]);
  assert.deepEqual(speakersOf([device(2, 'other')]), []);
});

test('a speaker is named with its place when it has one', () => {
  assert.equal(speakerName(device(1, 'satellite', 'Kitchen speaker', 'kitchen')), 'Kitchen speaker (kitchen)');
  assert.equal(speakerName(device(1, 'satellite', 'Kitchen speaker')), 'Kitchen speaker');
});

test('armed is not enrolled: only prints past the baseline move it, and it finishes when the wakes are heard', () => {
  assert.equal(settle(armed(), 2, 10).step, 'armed');
  const one = settle(armed(), 3, 10);
  assert.equal(one.step === 'armed' && one.heard, 1);
  assert.equal(settle(armed(), 5, 10).step, 'done');
});

test('a lapsed enrolment says how many wakes it did hear, and a late print does not undo it', () => {
  assert.deepEqual(settle(armed(), 3, 1000), { step: 'lapsed', device: device(1, 'satellite', 'Kitchen speaker', 'kitchen'), wakes: 3, heard: 1 });
  assert.equal(settle(armed(), 5, 1000).step, 'done');
  const lapsed = settle(armed(), 2, 1001);
  assert.equal(settle(lapsed, 5, 1002), lapsed);
});

test('the instruction counts down the wakes still to say', () => {
  const say = (s: EnrolState) => (s.step === 'armed' ? instruction(s) : '');
  assert.match(say(armed({ heard: 2 })), /Kitchen speaker \(kitchen\), 1 more time,/);
  assert.match(say(armed()), /Kitchen speaker \(kitchen\), 3 times,/);
});

test('each refusal has its own words, and an unknown failure is not blamed on the speaker', () => {
  assert.match(refusal(409), /Only a voice speaker/);
  assert.match(refusal(404), /isn't in the household/);
  assert.match(refusal(0), /Couldn't start/);
});
