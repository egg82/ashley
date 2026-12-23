// What controls a result offers under its body, by its kind and state: a code or model piece's runs, and an automation's
// proposal, install and shadow run. `ResultControls.tsx` draws them.
import type { BenchPiece, InstallProposal, InstallState, PieceKind, PieceRun, RunOutput, ShadowState, WorkshopKinds } from '../../api/types';
import { isModel, MODEL_LANGUAGE } from '../workshop/pieces/modelFacts.ts';

export interface RunControls {
  /** One Run button for each; empty on a closed bench. */
  languages: string[];
  /** Whether the text can be run at all: it has some, and no more than a run takes. */
  runnable: boolean;
  last: PieceRun | null;
}

export interface InstallControls {
  /** Her proposal waiting on the person; none on a closed bench. */
  proposal: InstallProposal | null;
  last: InstallState | null;
  /** The command an Uninstall takes back; null when there is nothing to take out. */
  uninstall: number | null;
  shadow: ShadowState | null;
  /** The command Stop shadow run takes back; null once it has ended. */
  stop: number | null;
  notInstalled: boolean;
  unanswered: string[];
}

/** The runs of a code piece; null for any other kind, or with no run to show and none to start. */
export function runControls(piece: BenchPiece, kind: PieceKind | undefined, rules: WorkshopKinds | null, closed: boolean): RunControls | null {
  if (kind?.format !== 'code') return null;
  const offered = rules?.run_languages ?? [];
  const languages = closed ? [] : isModel(kind) ? offered.filter((l) => l === MODEL_LANGUAGE) : offered;
  if (!piece.last_run && !languages.length) return null;
  const runnable = piece.body.trim() !== '' && piece.body.length <= (rules?.run_max_chars ?? 0);
  return { languages, runnable, last: piece.last_run };
}

/** The install and shadow run of an automation piece; null for any other kind. */
export function installControls(piece: BenchPiece, kind: PieceKind | undefined, closed: boolean): InstallControls | null {
  if (kind?.format !== 'automation') return null;
  const shown = piece.automation;
  const proposed = shown?.install_proposal ?? null;
  const last = shown?.last_install ?? null;
  const shadow = shown?.shadow_run ?? null;
  return {
    proposal: closed ? null : proposed,
    last,
    uninstall: last && last.action === 'install' && last.install_ending !== 'refused' ? last.seq : null,
    shadow,
    stop: shadow && !shadow.ended_at ? shadow.seq : null,
    notInstalled: !last && !proposed && !shadow,
    unanswered: shown?.unanswered_events ?? [],
  };
}

const ENDED: Record<RunOutput['run_outcome'], string> = {
  ran: 'Ran', timed_out: 'Ran out of time', out_of_memory: 'Ran out of memory', failed: "Didn't run", unknown: 'Output lost',
};

/** How a run ended, and whether that was good: null when that is not known, as when the output was lost, or a circuit
 *  script ran to its end over a circuit the checks do not call done. */
export function ended(out: RunOutput): { text: string; ok: boolean | null } {
  if (out.run_outcome === 'ran' && out.exit_code === null) return { text: 'Ended with no exit code', ok: false };
  if (out.run_outcome === 'ran') return { text: out.exit_code === 0 ? 'Ran' : `Ended with an error (exit ${out.exit_code})`, ok: out.exit_code !== 0 ? false : out.circuit && !out.circuit.done ? null : true };
  return { text: ENDED[out.run_outcome], ok: out.run_outcome === 'unknown' ? null : false };
}

/** What approving her proposal would do. */
export function proposalSays(p: InstallProposal): string {
  if (p.shadow) return `a shadow run: it records when it would have fired and changes nothing${p.turn_off ? `, beside ${p.turn_off}` : ''}`;
  return `installing it ${p.enabled ? 'enabled' : 'disabled'}${p.turn_off ? `, turning off ${p.turn_off}` : ''}`;
}

/** What the latest install or undo of one did to Home Assistant. */
export function installSays(last: InstallState): string {
  if (last.action === 'install') return `Installed as ${last.automation_id}${last.enabled === null ? '' : last.enabled ? ', enabled' : ', disabled'}`;
  return `Taken out of Home Assistant${last.turn_off ? `, ${last.turn_off} back on` : ''}`;
}
