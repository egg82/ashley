// What a model piece's simulations found: one line a study with the app's verdict on it, or why there is no number, and
// the stress-coloured view as a download where the run kept it. A simulation of an earlier version of the piece says so.
import type { BenchPiece, PieceSimulation } from '../../../api/types';
import { artifactNamed, fileNameOf } from './modelFacts';
import { anySolved, noStudiesText, studyText, verdictOf, type Study } from './simFacts';

function Row({ piece, sim, study }: { piece: BenchPiece; sim: PieceSimulation; study: Study }) {
  const skipped = 'skip_reason' in study;
  const verdict = verdictOf(sim.run, study);
  const view = !skipped && sim.run.run_output ? artifactNamed(sim.run.run_output, `out/${study.stress_view}`) : null;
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

function Simulation({ piece, sim }: { piece: BenchPiece; sim: PieceSimulation }) {
  const none = noStudiesText(sim.run, sim.studies);
  return (
    <div class="mchecks">
      {sim.run.piece_version < piece.piece_version && <p class="meta msim-note">This simulation is of an older version of the piece.</p>}
      {none ? <p class="meta msim-note">{none}</p> : (
        <ul aria-label="Simulation">
          {sim.studies?.map((s, i) => <Row key={i} piece={piece} sim={sim} study={s} />)}
        </ul>
      )}
      {anySolved([sim]) && (
        <p class="meta msim-note">Estimates for a solid part. A test print is the real check.</p>
      )}
    </div>
  );
}

export function ModelSims({ piece }: { piece: BenchPiece }) {
  return <>{piece.simulations.map((s) => <Simulation key={s.profile} piece={piece} sim={s} />)}</>;
}
