import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { ListedDevice, Voiceprint } from '../../api/types';
import { enrolFlow, type EnrolRoutes } from './enrolFlow.ts';

const dev = (id: number, form: ListedDevice['form']) =>
  ({ id, form, name: `d${id}`, place: '', audience: 'household', medium: 'spoken', takes_controls: false }) as ListedDevice;
const print = (device: string): Voiceprint => ({ device, enrolled_at: '2026-11-28T10:00:00Z' });

function setup(over: Partial<EnrolRoutes> = {}, at = { now: 0 }) {
  const store = { prints: [print('Hallway')] };
  const armed: number[] = [];
  const routes: EnrolRoutes = {
    devices: async () => [dev(1, 'satellite'), dev(2, 'house'), dev(3, 'other'), dev(4, 'satellite')],
    arm: async (id) => { armed.push(id); return { wakes: 2, until: new Date(1000).toISOString() }; },
    prints: async () => store.prints,
    held: () => store.prints.length,
    keep: (read) => void (store.prints = [...read]),
    ...over,
  };
  return { flow: enrolFlow(routes, () => at.now), store, armed, at };
}

test('the picker is the household read, kept to its satellites', async () => {
  const { flow, armed } = setup();
  await flow.pickSpeaker();
  assert.equal(flow.enrolment.value.step, 'picking');
  assert.deepEqual(flow.speakers.value?.map((d) => d.id), [1, 4]);
  assert.deepEqual(armed, []);
});

test('speakers that cannot be read are unknown, not an empty household', async () => {
  const { flow } = setup({ devices: async () => { throw new Error('503'); } });
  await flow.pickSpeaker();
  assert.equal(flow.speakers.value, null);
});

test('armed is waiting, not enrolled: it is done only once her prints show every wake', async () => {
  const { flow, store } = setup();
  await flow.enrolOn(dev(4, 'satellite'));
  assert.equal(flow.enrolment.value.step, 'armed');
  await flow.watchEnrolment();
  assert.equal(flow.enrolment.value.step, 'armed');
  store.prints = [...store.prints, print('d4')];
  await flow.watchEnrolment();
  const half = flow.enrolment.value;
  assert.equal(half.step === 'armed' && half.heard, 1);
  store.prints = [...store.prints, print('d4')];
  await flow.watchEnrolment();
  assert.equal(flow.enrolment.value.step, 'done');
});

test('a refusal shows its reason and never looks armed', async () => {
  const { flow } = setup({ arm: async () => { throw Object.assign(new Error('409'), { status: 409 }); } });
  await flow.enrolOn(dev(2, 'house'));
  const state = flow.enrolment.value;
  assert.equal(state.step, 'refused');
  assert.match(state.step === 'refused' ? state.why : '', /Only a voice speaker/);
});

test('an enrolment that runs out is lapsed with what it did hear, and a failed read does not hide the clock', async () => {
  const { flow, at } = setup({ prints: async () => { throw new Error('down'); } });
  await flow.enrolOn(dev(4, 'satellite'));
  at.now = 1500;
  await flow.watchEnrolment();
  assert.equal(flow.enrolment.value.step, 'lapsed');
});

test('leaving puts the card back to the button', async () => {
  const { flow } = setup();
  await flow.pickSpeaker();
  flow.leaveEnrolment();
  assert.equal(flow.enrolment.value.step, 'idle');
});
