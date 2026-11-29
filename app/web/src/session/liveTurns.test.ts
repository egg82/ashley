import assert from 'node:assert/strict';
import { afterEach, mock, test } from 'node:test';
import { markState, type Facts } from '../shell/her/ladder.ts';
import { liveTurns } from './liveTurns.ts';

afterEach(() => mock.timers.reset());

test('a turn is believed until it ends, is replaced, or its time runs out', () => {
  mock.timers.enable({ apis: ['setTimeout'] });
  const turns = liveTurns();
  turns.hear('a', 'thinking', 1000);
  assert.equal(turns.has('thinking'), true);
  turns.hear('a', 'speaking', 1000);
  assert.equal(turns.has('thinking'), false, 'the same turn in a new state replaces the old one');
  assert.equal(turns.has('speaking'), true);
  mock.timers.tick(999);
  assert.equal(turns.has('speaking'), true);
  mock.timers.tick(1);
  assert.equal(turns.top(), 'idle', 'a state the feed never ended is dropped');
  turns.hear('b', 'listening', 1000);
  turns.hear('b', 'idle', 0);
  assert.equal(turns.top(), 'idle');
});

test('a feed that was lost forgets every turn, and a forgotten turn cannot expire into a later one', () => {
  mock.timers.enable({ apis: ['setTimeout'] });
  const turns = liveTurns();
  turns.hear('a', 'speaking', 1000);
  turns.lost();
  assert.equal(turns.top(), 'idle');
  turns.hear('a', 'listening', 5000);
  mock.timers.tick(1000);
  assert.equal(turns.top(), 'listening');
});

test('the kiosk reads speaking over thinking over listening across live turns', () => {
  const turns = liveTurns();
  turns.hear('a', 'listening', 1e6);
  assert.equal(turns.top(), 'listening');
  turns.hear('b', 'thinking', 1e6);
  assert.equal(turns.top(), 'thinking');
  turns.hear('c', 'speaking', 1e6);
  assert.equal(turns.top(), 'speaking');
  turns.lost();
});

const none: Facts = {
  unreachable: false, checking: false, hearing: null, speaking: false, liveSpeaking: false, asked: 0,
  remembering: 0, working: false, liveThinking: false, liveListening: false,
};

test('the shell reads the person talking over a live turn speaking, which the kiosk does not', () => {
  const turns = liveTurns();
  turns.hear('a', 'speaking', 1e6);
  const facts = { ...none, liveSpeaking: turns.has('speaking') };
  assert.equal(markState({ ...facts, hearing: 'listening' }), 'listening');
  assert.equal(turns.top(), 'speaking');
  assert.equal(markState({ ...facts, asked: 1 }), 'speaking');
  turns.lost();
});
