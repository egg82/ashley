// A model piece (a code piece in `build123d`): what its latest run made, as a 3D picture edge to edge, the checks the
// run reported, what its simulations found and what printing it needs, the source folded under them and the downloads at the foot. A piece never run, or whose run kept no model, says so in the
// picture's place.
import type { BenchPiece, PieceKind, RunOutput } from '../../../api/types';
import { CodeBlock } from '../../../highlight/CodeBlock';
import { languageNamed } from '../../../highlight/languages';
import { ModelCanvas } from './ModelCanvas';
import { ModelChecks } from './ModelChecks';
import { ModelPrint } from './ModelPrint';
import { ModelSims } from './ModelSims';
import { Foot } from './Status';
import { DOWNLOADS, GLB, artifactNamed, fileNameOf, outputOf, partsAt } from './modelFacts';
import { anySolved } from './simFacts';

function Downloads({ piece, out }: { piece: BenchPiece; out: RunOutput }) {
  const got = DOWNLOADS.flatMap((d) => {
    const a = artifactNamed(out, d.name);
    return a?.url ? [{ ...d, url: a.url }] : [];
  });
  if (!got.length) return null;
  return (
    <Foot say={<span class="meta">Download</span>}>
      {got.map((d) => <a key={d.name} class="btn sm" href={d.url} aria-label={`Download ${d.label}`} download={fileNameOf(piece.title, d.ext)}>{d.label}</a>)}
    </Foot>
  );
}

function Empty({ piece }: { piece: BenchPiece }) {
  const last = piece.last_run;
  const why = !last ? 'Not run yet. Run it to see the model.'
    : !last.run_output ? 'The last run left no result.'
    : last.run_output.run_outcome === 'ran' ? 'The last run made no model: it never called show().'
    : 'The last run did not finish, so there is no model.';
  return <p class="mview-none meta">{why}</p>;
}

export function ModelView({ piece, kind }: { piece: BenchPiece; kind: PieceKind }) {
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to write in it.</span></div>;
  const out = outputOf(piece);
  const glb = out ? artifactNamed(out, GLB) : null;
  // A design run has no simulation's check, so "no checks" would deny the verdict on the line above.
  const onlySimulated = out?.report?.checks.length === 0 && anySolved(piece.simulations);
  return (
    <div class="pbody bleed pmodel">
      {glb?.url && piece.last_run
        ? <ModelCanvas url={glb.url} runId={piece.last_run.run_id} title={piece.title} parts={partsAt(out?.report?.parts ?? [])} />
        : <Empty piece={piece} />}
      <div class="ppad">
        <ModelSims piece={piece} />
        {out && !onlySimulated && <ModelChecks report={out.report} />}
        {out?.report && <ModelPrint report={out.report} />}
        <details class="pfold">
          <summary class="meta">Source</summary>
          <div class="code"><CodeBlock code={piece.body} language={languageNamed(kind.language)} /></div>
        </details>
        {out && <Downloads piece={piece} out={out} />}
      </div>
    </div>
  );
}
