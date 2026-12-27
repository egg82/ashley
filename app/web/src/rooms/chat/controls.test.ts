import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { BenchPiece, PieceKind } from '../../api/types';
import { ended, installControls, installSays, proposalSays } from './controls.ts';

const automation = { format: 'automation', language: null } as unknown as PieceKind;
const installed = (of: object) => ({ automation: { install_proposal: null, last_install: null, shadow_run: null, unanswered_events: [], ...of } }) as unknown as BenchPiece;
const last = (action: string, install_ending: string | null, more: object = {}) => ({ seq: 7, action, install_ending, ...more });

test('her proposal waits on the person, except on a closed bench', () => {
  const p = installed({ install_proposal: { seq: 3 } });
  assert.equal(installControls(p, automation, false)?.proposal?.seq, 3);
  assert.equal(installControls(p, automation, true)?.proposal, null);
  assert.equal(installControls(p, automation, true)?.notInstalled, false);
  assert.equal(installControls(installed({}), automation, false)?.notInstalled, true);
});

test('an install can be taken out unless it was refused; an uninstall cannot', () => {
  const out = (l: object) => installControls(installed({ last_install: l }), automation, false)?.uninstall;
  assert.equal(out(last('install', 'done')), 7);
  assert.equal(out(last('install', 'failed')), 7);
  assert.equal(out(last('install', null)), 7);
  assert.equal(out(last('install', 'refused')), null);
  assert.equal(out(last('uninstall', 'done')), null);
});

test('a shadow run can be stopped until it has ended', () => {
  const stop = (ended_at: string | null) => installControls(installed({ shadow_run: { seq: 9, ended_at } }), automation, false)?.stop;
  assert.equal(stop(null), 9);
  assert.equal(stop('2026-12-20T10:00:00Z'), null);
});

test('a lost output is neither good nor bad, and a missing exit code is not zero', () => {
  assert.deepEqual(ended({ run_outcome: 'ran', exit_code: 0 } as never), { text: 'Ran', ok: true });
  assert.deepEqual(ended({ run_outcome: 'ran', exit_code: 1 } as never), { text: 'Ended with an error (exit 1)', ok: false });
  assert.deepEqual(ended({ run_outcome: 'ran', exit_code: null } as never), { text: 'Ended with no exit code', ok: false });
  assert.deepEqual(ended({ run_outcome: 'unknown' } as never), { text: 'Output lost', ok: null });
  assert.deepEqual(ended({ run_outcome: 'timed_out' } as never), { text: 'Ran out of time', ok: false });
});

test('a proposal and an install say what they do to the house', () => {
  assert.equal(proposalSays({ shadow: false, enabled: false, turn_off: 'automation.old' } as never), 'installing it disabled, turning off automation.old');
  assert.match(proposalSays({ shadow: true, turn_off: null } as never), /^a shadow run: .* changes nothing$/);
  assert.equal(installSays(last('install', 'done', { automation_id: 'a1', enabled: true }) as never), 'Installed as a1, enabled');
  assert.equal(installSays(last('uninstall', 'done', { turn_off: 'automation.old' }) as never), 'Taken out of Home Assistant, automation.old back on');
});
