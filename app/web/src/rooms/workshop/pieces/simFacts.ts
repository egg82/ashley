// A model piece's simulations read for the card: what to say of a run with no study to show, of one study, and which of
// the run's checks judged it.
import type { PieceRun, PieceSimulation, ReportCheck } from '../../../api/types';
import { numText } from './modelFacts.ts';

export type Study = NonNullable<PieceSimulation['studies']>[number];

const SKIPPED: Record<string, string> = {
  too_large: 'its mesh is bigger than can be solved here',
  mesh_failed: 'its shape could not be meshed',
  not_solved: 'the solve did not settle on an answer',
  over_time: 'solving it took too long',
  face_not_found: 'a face the study names is not on the part',
  unknown_material: 'there are no figures for this material',
};

/** What is said in place of the studies; null when there are some to list. */
export function noStudiesText(run: PieceRun, studies: readonly Study[] | null): string | null {
  const out = run.run_output;
  if (!out) return 'The simulation has no result.';
  if (out.run_outcome !== 'ran' || out.exit_code !== 0) return 'The simulation did not finish.';
  if (!studies) return 'The simulation’s results could not be read.';
  return studies.length ? null : 'The script declares no study, so nothing was solved.';
}

export function anySolved(sims: readonly PieceSimulation[]): boolean {
  return sims.some((s) => s.studies?.some((study) => !('skip_reason' in study)));
}

export function studyText(study: Study): string {
  const name = `${study.material} ${study.part}`;
  if (!('skip_reason' in study)) {
    return `${name}: weakest at ${numText(study.safety_factor_low)} times the load, ${numText(study.min_safety_factor)} needed`;
  }
  if (study.skip_reason === 'not_asked') return `${name}: not part of this simulation`;
  return `${name}: not analysed, ${SKIPPED[study.skip_reason] ?? study.detail}`;
}

/** The app's verdict on a solved study, from the run's checks; null when the run's report gives none. */
export function verdictOf(run: PieceRun, study: Study): ReportCheck['verdict'] | null {
  if ('skip_reason' in study) return null;
  const found = run.run_output?.report?.checks.find(
    (c) => c.name === `fea_safety_factor:${study.part}` && c.actual === study.safety_factor_low);
  return found?.verdict ?? null;
}
