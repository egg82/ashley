// A model piece's simulations read for the card: what to say of a run with nothing to list, of one study, motion or check
// of a tolerance fit, and which of the run's checks judged it.
import type { PieceFit, PieceMotions, PieceRun, PieceSimulation, PieceStudies, ReportCheck } from '../../../api/types';
import { numText } from './modelFacts.ts';

export type Study = NonNullable<PieceStudies['studies']>[number];
export type Motion = NonNullable<PieceMotions['motions']>[number];
type Solved = Exclude<Motion, { skip_reason: string }>;
export type FitRun = Exclude<NonNullable<PieceFit['fit']>, { skip_reason: string }>;
type FitSkipped = Exclude<NonNullable<PieceFit['fit']>, FitRun>;
export type FitCheck = FitRun['fit_checks'][number];

const SKIPPED: Record<string, string> = {
  too_large: 'its mesh is bigger than can be solved here',
  mesh_failed: 'its shape could not be meshed',
  not_solved: 'the solve did not settle on an answer',
  over_time: 'solving it took too long',
  face_not_found: 'a face the study names is not on the part',
  unknown_material: 'there are no figures for this material',
};

const MOTION_SKIPPED: Record<string, string> = {
  too_many_steps: 'it has more steps than can be checked here',
  over_time: 'checking it took too long',
  nothing_to_hit: 'no part shown moves against another',
};

/** What is said in place of the studies or motions; null when there are some to list. */
export function noResultText(sim: PieceSimulation): string | null {
  const out = sim.run.run_output;
  if (!out) return 'The simulation has no result.';
  if (out.run_outcome !== 'ran' || out.exit_code !== 0) return 'The simulation did not finish.';
  const found = sim.profile === 'fea' ? sim.studies : sim.profile === 'motion' ? sim.motions : sim.fit;
  if (!found) return 'The simulation’s results could not be read.';
  if (sim.profile === 'tolerance') return sim.fit && 'skip_reason' in sim.fit ? fitSkipText(sim.fit) : null;
  if (sim.profile === 'fea' ? sim.studies?.length : sim.motions?.length) return null;
  return sim.profile === 'fea'
    ? 'The script declares no study, so nothing was solved.'
    : 'The script declares no motion, so nothing was moved.';
}

export function anySolved(sims: readonly PieceSimulation[]): boolean {
  return sims.some((s) => {
    if (s.profile === 'tolerance') return !!s.fit && !('skip_reason' in s.fit) && s.fit.fit_checks.length > 0;
    return (s.profile === 'fea' ? s.studies : s.motions)?.some((found) => !('skip_reason' in found));
  });
}

export function studyText(study: Study): string {
  const name = `${study.material} ${study.part}`;
  if (!('skip_reason' in study)) {
    return `${name}: holds ${numText(study.safety_factor_low)} times the load, needs ${numText(study.min_safety_factor)}`;
  }
  if (study.skip_reason === 'not_asked') return `${name}: not part of this simulation`;
  return `${name}: not analysed, ${SKIPPED[study.skip_reason] ?? study.detail}`;
}

const percent = (share: number): string => `${Math.round(share * 100)}%`;

function hitText({ a, b, from_share, to_share, as_drawn }: Solved['hits'][number]): string {
  const [from, to] = [percent(from_share), percent(to_share)];
  const where = from === to ? `at ${from} of the way` : `first at ${from} of the way, last at ${to}`;
  return `${a} and ${b} overlap${from === to ? '' : ','} ${where} (${as_drawn ? 'they overlap as drawn too' : 'clear as drawn'})`;
}

function gapText(gap: Solved['gap']): string {
  if (!gap) return 'the smallest gap was not measured';
  const where = `at ${percent(gap.at_share)} of the way`;
  const mm = numText(gap.gap_mm);
  return mm === '0' ? `${gap.a} and ${gap.b} touch ${where}` : `the smallest gap is ${mm} mm, between ${gap.a} and ${gap.b}, ${where}`;
}

export function motionText(motion: Motion): string {
  if ('skip_reason' in motion) {
    if (motion.skip_reason === 'not_asked') return `${motion.motion}: not part of this simulation`;
    return `${motion.motion}: not checked, ${MOTION_SKIPPED[motion.skip_reason] ?? motion.detail}`;
  }
  if (motion.hits.length) return `${motion.motion}: ${motion.hits.map(hitText).join(' · ')}`;
  return `${motion.motion}: nothing overlaps; ${gapText(motion.gap)}`;
}

const words = (name: string): string => name.replaceAll('_', ' ');

const andList = (items: readonly string[]): string =>
  items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`;

const sizeText = (value: number, unit: string): string => `${numText(value)} ${unit}`.trim();

function fitSkipText(fit: FitSkipped): string {
  if (fit.skip_reason === 'too_many_corners') {
    const names = andList(fit.ranges.map((r) => words(r.name)));
    return `Fit not checked: ${names} have ${fit.corners} combinations of ends, too many to run here.`;
  }
  return 'Fit not checked: no measurement with a ± was tried at its ends.';
}

/** The sizes each range was tried at, a guessed measurement marked. */
export function rangeText(fit: FitRun): string {
  return fit.ranges
    .map((r) => `${words(r.name)} ${numText(r.low)} to ${sizeText(r.high, r.unit)}${r.guessed ? ' (a guess)' : ''}`)
    .join(' · ');
}

/** What kept a fit from trying every combination of ends; empty when nothing did. */
export function shortfallText(fit: FitRun): string[] {
  const of = `of ${fit.corners} combinations of sizes`;
  return [
    fit.not_built_total ? `${fit.not_built_total} ${of} could not be built.` : '',
    fit.over_time_total ? `The time ran out before ${fit.over_time_total} ${of}.` : '',
    fit.unvaried.length ? `Not tried at its ends, being read at some sizes only: ${andList(fit.unvaried.map(words))}.` : '',
    fit.fit_checks.length ? '' : 'No check was compared, so nothing here says it fits.',
  ].filter(Boolean);
}

/** The sizes a check fails at: what every failing combination shares when that alone decides it, else the first one. */
function whenText(check: FitCheck, fit: FitRun): string {
  const [first = []] = check.fails_at;
  const shared = first.filter((size) => check.fails_at.every((at) => at.some((o) => o.name === size.name && o.at_value === size.at_value)));
  const listed = check.fails_at.length === check.fails_total;
  const decides = listed && check.fails_total === 2 ** (fit.ranges.length - shared.length);
  if (decides && !shared.length) return 'at every end tried';
  const sizes = (decides ? shared : first).map((s) => `${words(s.name)} is ${sizeText(s.at_value, s.unit)}`);
  const more = decides || check.fails_total === 1 ? '' : `, and at ${check.fails_total - 1} more`;
  return `when ${andList(sizes)}${more}`;
}

export function fitCheckText(check: FitCheck, fit: FitRun): string {
  const [kind, a, b] = check.check.split(':');
  const apart = kind === 'parts_apart' && a !== undefined && b !== undefined;
  const name = apart ? `${a} and ${b}` : words(check.check);
  if (check.fit_verdict === 'fail') {
    const fails = apart ? 'overlap' : 'fails';
    if (!check.fails_middle) return `${name}: ${fails} ${whenText(check, fit)}`;
    return `${name}: ${fails} at the middle sizes${check.fails_total ? `, and ${whenText(check, fit)}` : ''}`;
  }
  const holds = apart ? 'stay apart' : 'holds';
  if (check.fit_verdict === 'pass') return `${name}: ${holds} at every end tried`;
  if (check.fit_verdict === 'unconfirmed') return `${name}: ${holds} at every end tried, but this rests on a guess`;
  return `${name}: not shown to ${apart ? 'stay apart' : 'hold'} at every end`;
}

const checkOf = (run: PieceRun, name: string): ReportCheck | undefined => run.run_output?.report?.checks.find((c) => c.name === name);

/** The app's verdict on a solved motion, from the run's checks; null when the run's report gives none. */
export function motionVerdictOf(run: PieceRun, motion: Motion): ReportCheck['verdict'] | null {
  if ('skip_reason' in motion) return null;
  return checkOf(run, `motion_overlap:${motion.motion}`)?.verdict ?? null;
}

/** The app's verdict on a solved study, from the run's checks; null when the run's report gives none. */
export function verdictOf(run: PieceRun, study: Study): ReportCheck['verdict'] | null {
  if ('skip_reason' in study) return null;
  const found = run.run_output?.report?.checks.find(
    (c) => c.name === `fea_safety_factor:${study.part}` && c.actual === study.safety_factor_low);
  return found?.verdict ?? null;
}
