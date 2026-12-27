// Contract 18 to 22, blind: voice.ts is the one owner of playback on a page. A tagged send opens a window in that tab
// only; her new voiced turns play in it; tapping record stops her before the microphone opens; the window closes on her
// first non-follows turn, after voice_s, or on the next send.
import assert from 'node:assert/strict';
import { afterEach, test } from 'node:test';
import { bind, hers, install, load, person, playing, settle, tick, uninstall, type Loaded, type World } from './voiceBlindFakes.ts';

afterEach(() => uninstall());

async function page(limit?: number): Promise<{ w: World; m: Loaded }> {
  const w = install();
  if (limit !== undefined) w.limits.voice_s = limit;
  const m = await load();
  bind(m);
  return { w, m };
}

const seen = (...ids: number[]): ReadonlySet<number> => new Set(ids);

test('c18: nothing plays but a voiced turn of hers, new since a send said aloud from this tab', async () => {
  const silent: Record<string, [(m: Loaded) => void, Parameters<Loaded['voice']['offer']>[0]]> = {
    'already shown at the send': [(m) => m.voice.awaitVoice(seen(1, 2)), [person(1), hers(2)]],
    "no voice, or a person's": [(m) => m.voice.awaitVoice(seen(1)), [person(1), { ...person(5), voiced: true }, hers(6, false)]],
    'no send from this tab': [() => {}, [person(1), hers(2)]],
    'a typed send': [(m) => { m.voice.awaitVoice(seen(1)); m.voice.stopVoice(); }, [person(1), hers(2)]],
  };
  for (const [why, [before, turns]] of Object.entries(silent)) {
    const { w, m } = await page();
    before(m);
    m.voice.offer(turns);
    await settle();
    assert.deepEqual([w.played, w.fetched], [[], []], why);
    uninstall();
  }
});

test('c18: two tabs read the same turn and only the one that sent it plays', async () => {
  const sender = await page();
  const reader = await load();
  bind(reader);
  sender.m.voice.awaitVoice(seen(1));
  const turns = [person(1), hers(2)];
  sender.m.voice.offer(turns);
  reader.voice.offer(turns);
  await settle();
  assert.deepEqual(sender.w.played, [2], 'one play for the page that opened the window, none for the other');
});

test('c19: tapping record while she plays stops her before the microphone opens', async () => {
  const { w, m } = await page();
  m.voice.awaitVoice(seen(1));
  m.voice.offer([person(1), hers(2, true, true), hers(3)]);
  await settle();
  assert.deepEqual(w.played, [2]);
  const t = m.talk(async () => ({ text: 'ok' }), () => {}, () => {});
  t.start();
  await settle();
  const stopped = w.log.indexOf('audio.pause');
  const opened = w.log.indexOf('mic.open');
  assert.ok(stopped >= 0 && opened >= 0, 'she was paused and the microphone opened');
  assert.ok(stopped < opened, 'paused first');
  assert.equal(playing(m), null);
  assert.equal(w.audios.some((a) => !a.paused), false);
  w.audios[0]!.finish();
  await settle();
  assert.deepEqual(w.played, [2], 'the turn that waited does not start after the stop');
});

test('c22: the window closes on her first non-follows turn, voiced or not, and on the next send', async () => {
  for (const voiced of [true, false]) {
    const { w, m } = await page();
    m.voice.awaitVoice(seen(1));
    m.voice.offer([person(1), hers(4, voiced)]);
    await settle();
    w.audios.find((a) => !a.paused)?.finish();
    m.voice.offer([person(1), hers(4, voiced), hers(9)]);
    await settle();
    assert.deepEqual(w.played, voiced ? [4] : [], 'a later voiced turn of hers (a wake, say) is not this exchange');
    assert.equal(playing(m), null);
    uninstall();
  }
  const { w, m } = await page();
  m.voice.awaitVoice(seen(1));
  m.voice.awaitVoice(seen(1, 2, 3, 4));
  m.voice.offer([person(1), hers(2), person(3), hers(4)]);
  await settle();
  assert.deepEqual(w.played, [], 'what was new at the first send is old at the second');
  m.voice.offer([person(1), hers(2), person(3), hers(4), person(5), hers(6)]);
  await settle();
  assert.deepEqual(w.played, [6]);
});

test('c22: the window closes after voice_s, by the served value', async () => {
  for (const [limit, before, after] of [[120, 119_000, 121_000], [30, 29_000, 31_000]] as const) {
    uninstall();
    const early = await page(limit);
    early.m.voice.awaitVoice(seen(1));
    await settle();
    tick(before);
    early.m.voice.offer([person(1), hers(2)]);
    await settle();
    assert.deepEqual(early.w.played, [2], `still open at ${before} ms of a ${limit} s window`);
    uninstall();
    const late = await page(limit);
    late.m.voice.awaitVoice(seen(1));
    await settle();
    tick(after);
    late.m.voice.offer([person(1), hers(2)]);
    await settle();
    assert.deepEqual(late.w.played, [], `closed at ${after} ms of a ${limit} s window`);
  }
});
