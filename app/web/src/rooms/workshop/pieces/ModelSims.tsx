// What a model piece's simulations found: one line a study, a motion or a check of a tolerance fit with the app's verdict
// on it, or why there is no answer, and a study's stress-coloured view as a download where the run kept it. A simulation of an earlier version of
// the piece says so.
import type { BenchPiece, PieceRun, PieceSimulation } from '../../../api/types';
import { artifactNamed, fileNameOf } from './modelFacts';
import {
  anySolved, fitCheckText, motionText, motionVerdictOf, noResultText, rangeText, shortfallText, studyText, verdictOf,
  type FitRun, type Motion, type Study,
} from './simFacts';

function StudyRow({ piece, run, study }: { piece: BenchPiece; run: PieceRun; study: Study }) {
  const skipped = 'skip_reason' in study;
  const verdict = verdictOf(run, study);
  const view = !skipped && run.run_output ? artifactNamed(run.run_output, `out/${study.stress_view}`) : null;
  return (
    <li class="mcheck" data-verdict={verdict ?? 'none'}>
      <span class="mcheck-v">{skipped ? 'skipped' : verdict}</span>
      <span class="msim-say">{studyText(study)}</span>
      {view?.url && (
        <a class="btn sm" href={view.url} aria-label={`Download the stress view of ${study.part}`}
          download={fileNameOf(`${piece.title} stress ${study.part}`, 'glb')}>Stress view</a>
      )}
    </li>
  );
}

function MotionRow({ run, motion }: { run: PieceRun; motion: Motion }) {
  const verdict = motionVerdictOf(run, motion);
  return (
    <li class="mcheck" data-verdict={verdict ?? 'none'}>
      <span class="mcheck-v">{'skip_reason' in motion ? 'skipped' : verdict}</span>
      <span class="msim-say">{motionText(motion)}</span>
    </li>
  );
}

function Fit({ fit }: { fit: FitRun }) {
  return (
    <>
      <p class="meta msim-note">Fit tried at {rangeText(fit)}</p>
      {shortfallText(fit).map((line) => <p key={line} class="meta msim-note">{line}</p>)}
      <ul aria-label="Tolerance fit">
        {fit.fit_checks.map((c) => (
          <li key={c.check} class="mcheck" data-verdict={c.fit_verdict}>
            <span class="mcheck-v">{c.fit_verdict === 'unfinished' ? 'not shown' : c.fit_verdict}</span>
            <span class="msim-say">{fitCheckText(c, fit)}</span>
          </li>
        ))}
      </ul>
    </>
  );
}

const NOTES = {
  fea: 'Estimates for a solid part. A test print is the real check.',
  motion: 'Only the steps of each motion were looked at, not between them.',
  tolerance: 'Only the two ends of each range were tried, not the sizes between.',
};

function Simulation({ piece, sim }: { piece: BenchPiece; sim: PieceSimulation }) {
  const none = noResultText(sim);
  return (
    <div class="mchecks">
      {sim.run.piece_version < piece.piece_version && <p class="meta msim-note">This simulation is of an older version of the piece.</p>}
      {none ? <p class="meta msim-note">{none}</p> : sim.profile === 'tolerance' ? (
        sim.fit && !('skip_reason' in sim.fit) && <Fit fit={sim.fit} />
      ) : (
        <ul aria-label="Simulation">
          {sim.profile === 'fea'
            ? sim.studies?.map((s, i) => <StudyRow key={i} piece={piece} run={sim.run} study={s} />)
            : sim.motions?.map((m) => <MotionRow key={m.motion} run={sim.run} motion={m} />)}
        </ul>
      )}
      {anySolved([sim]) && (
        <p class="meta msim-note">{NOTES[sim.profile]}</p>
      )}
    </div>
  );
}

export function ModelSims({ piece }: { piece: BenchPiece }) {
  return <>{piece.simulations.map((s) => <Simulation key={s.profile} piece={piece} sim={s} />)}</>;
}
