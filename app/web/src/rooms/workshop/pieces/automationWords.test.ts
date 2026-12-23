import assert from 'node:assert/strict';
import { test } from 'node:test';
import { automationWords, type Line, triggerLine } from './automationWords.ts';

const says = (lines: Line[]): unknown[] => lines.map((l) => (l.sub ? [l.says, says(l.sub)] : l.says));

test('triggers, conditions and actions are sentences, with the ids kept beside them', () => {
  const got = automationWords({
    triggers: [
      { trigger: 'state', entity_id: 'sensor.balcony_soil', to: 'dry', for: { minutes: 10 } },
      { trigger: 'time', at: '07:30:00' },
      { platform: 'numeric_state', entity_id: 'sensor.balcony_moisture', below: 30 },
      { trigger: 'sun', event: 'sunset', offset: '-00:20:00' },
    ],
    conditions: [{ condition: 'state', entity_id: 'weather.home', state: 'sunny' }, { condition: 'time', after: '07:00:00', before: '21:00:00' }],
    actions: [
      { action: 'switch.turn_on', target: { entity_id: 'switch.balcony_pump' } },
      { delay: { seconds: 40 } },
      { service: 'notify.send_message', data: { message: 'The balcony is watered.' } },
      { action: 'light.turn_on', target: { area_id: 'hall' }, data: { brightness_pct: 40 } },
    ],
  });
  assert.deepEqual(says(got.triggers), ['Balcony soil turns dry and stays so for 10 minutes', 'At 07:30', 'Balcony moisture goes below 30', 'At 20 minutes before sunset']);
  assert.deepEqual(says(got.conditions), ['Home is sunny', 'It is between 07:00 and 21:00']);
  assert.deepEqual(says(got.actions), ['Turn on balcony pump', 'Wait 40 seconds', 'Send a notification: “The balcony is watered.”', 'Light: turn on area hall, with brightness pct 40']);
  assert.deepEqual(got.triggers[0]!.ids, ['sensor.balcony_soil']);
  assert.deepEqual(got.actions[0]!.ids, ['switch.balcony_pump']);
});

test('a template condition and a lone object are not lost', () => {
  const got = automationWords({ trigger: { trigger: 'sun', event: 'sunset' }, conditions: '{{ is_state("sun.sun", "below_horizon") }}', actions: { stop: 'done' } });
  assert.deepEqual(says(got.triggers), ['At sunset']);
  assert.deepEqual(says(got.conditions), ['This template is true: {{ is_state("sun.sun", "below_horizon") }}']);
  assert.deepEqual(says(got.actions), ['Stop: done']);
});

test('nested steps are said under the step that holds them', () => {
  const on = { action: 'light.turn_on', target: { entity_id: 'light.hall' } };
  const got = automationWords({ actions: [
    { choose: [{ conditions: [{ condition: 'state', entity_id: 'person.ben', state: 'home' }], sequence: [on] }], default: [{ delay: '00:01:00' }] },
    { if: [{ or: ['{{ x }}'] }], then: [on] },
    { repeat: { count: 3, sequence: [on] } },
  ] });
  assert.deepEqual(says(got.actions), [
    ['Choose one', [['When ben is home', ['Turn on hall']], ['Otherwise', ['Wait 1 minute']]]],
    ['If', [['Any of these', ['This template is true: {{ x }}']], ['Then', ['Turn on hall']]]],
    ['Repeat 3 times', ['Turn on hall']],
  ]);
});

test('an option keeps the conditions inside its groups', () => {
  const got = automationWords({ actions: [{ choose: [{ conditions: [{ or: ['{{ x }}', { condition: 'state', entity_id: 'person.ben', state: 'home' }] }], sequence: [{ stop: 'done' }] }] }] });
  assert.deepEqual(says(got.actions), [
    ['Choose one', [['When', [['Any of these', ['This template is true: {{ x }}', 'Ben is home']], ['Then', ['Stop: done']]]]]],
  ]);
});

test('what kind of thing is switched is said unless every target names it', () => {
  const got = automationWords({ actions: [
    { action: 'light.turn_off', target: { entity_id: 'all' } },
    { action: 'light.turn_off', target: { entity_id: 'light.hall', area_id: 'attic' } },
    { action: 'light.turn_off', target: { entity_id: ['light.hall', 'light.attic'] } },
  ] });
  assert.deepEqual(says(got.actions), ['Light: turn off all', 'Light: turn off hall and area attic', 'Turn off hall and attic']);
});

test('a step turned off by a template says so', () => {
  const got = automationWords({ actions: [{ stop: 'done', enabled: '{{ x }}' }, { stop: 'done', enabled: true }] });
  assert.deepEqual(says(got.actions), ['Stop: done, enabled {{ x }}', 'Stop: done']);
});

test('a key no sentence covers, a step turned off and an unknown kind are still said', () => {
  const got = automationWords({
    triggers: [{ trigger: 'mqtt', topic: 'bench/door' }],
    actions: [{ action: 'switch.turn_off', entity_id: 'switch.fan', response_variable: 'r', enabled: false }, { wait_for_trigger: [], timeout: 30 }, { mystery: 4 }],
  });
  assert.deepEqual(says(got.triggers), ['A mqtt trigger, topic bench/door']);
  assert.deepEqual(says(got.actions), ['Turn off fan, response variable r (turned off)', ['Wait for, timeout 30', []], 'A step, mystery 4']);
});

test('the tile line is the first trigger, and nothing for a body with none', () => {
  assert.equal(triggerLine(JSON.stringify({ triggers: [{ trigger: 'sun', event: 'sunset' }, { trigger: 'time', at: '07:00' }] })), 'At sunset, or 1 more');
  assert.equal(triggerLine('{}'), null);
  assert.equal(triggerLine('not json'), null);
});
