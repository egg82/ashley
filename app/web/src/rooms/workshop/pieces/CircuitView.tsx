// A circuit piece (a code piece in `circuit`): the schematic its latest run drew and the board it laid out beside it, their
// checks, the parts list, the source folded under them and the run's files at the foot. The drawing is made from the piece's own script, so it is only ever an image:
// an SVG put into the page could run script there.
import type { BenchPiece, CircuitBoard, CircuitBomLine, PieceKind, RunOutput } from '../../../api/types';
import { CodeBlock } from '../../../highlight/CodeBlock';
import { languageNamed } from '../../../highlight/languages';
import { boardModel, boardText, noBoardPictureText } from './boardFacts';
import { CircuitChecks } from './CircuitChecks';
import { footprintName, keptFiles, noSchematicText, type Kept } from './circuitFacts';
import { ModelCanvas } from './ModelCanvas';
import { outputOf } from './modelFacts';
import { Foot } from './Status';

function Parts({ lines }: { lines: CircuitBomLine[] }) {
  if (!lines.length) return null;
  return (
    <div class="md-scroll">
      <table class="md-table">
        <thead><tr><th>Parts</th><th>Value</th><th>Footprint</th><th>Qty</th></tr></thead>
        <tbody>
          {lines.map((l) => (
            <tr key={l.references.join()}><td>{l.references.join(', ')}</td><td>{l.value}</td><td>{footprintName(l.footprint)}</td><td>{l.quantity}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Board({ board, out, runId, title }: { board: CircuitBoard; out: RunOutput; runId: number; title: string }) {
  const model = boardModel(out);
  return (
    <figure class="pboard">
      {model?.url ? <ModelCanvas url={model.url} runId={runId} title={`the board of ${title}`} /> : <p class="mview-none meta">{noBoardPictureText(board, out)}</p>}
      <figcaption class="meta">{boardText(board)}{model?.url && ' The picture shows copper and solder mask only, not the parts.'}</figcaption>
    </figure>
  );
}

function Downloads({ files, failed }: { files: Kept[]; failed: boolean }) {
  if (!files.length) return null;
  return (
    <Foot say={<span class="meta">{failed ? 'Download. This board did not pass, so don\'t send it to a fab.' : 'Download'}</span>}>
      {files.map((f) => <a key={f.file} class="btn sm" href={f.url} download={f.file}>{f.file}</a>)}
    </Foot>
  );
}

export function CircuitView({ piece, kind }: { piece: BenchPiece; kind: PieceKind }) {
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to write in it.</span></div>;
  const out = outputOf(piece);
  const files = keptFiles(out?.artifacts ?? []);
  const board = out?.circuit?.board ?? null;
  const sheets = files.filter((f) => f.drawing);
  return (
    <div class="pbody bleed pcircuit">
      <div class={board ? 'pcircuit-pair' : undefined}>
        <div>
          {sheets.length
            ? sheets.map((s) => <img key={s.file} class="pschematic" src={s.url} alt={`Schematic of ${piece.title}, ${s.file}`} />)
            : <p class="mview-none meta">{noSchematicText(piece.last_run !== null, out)}</p>}
        </div>
        {board && out && piece.last_run && <Board board={board} out={out} runId={piece.last_run.run_id} title={piece.title} />}
      </div>
      <div class="ppad">
        {piece.last_run && <CircuitChecks out={out} />}
        {out?.circuit && <Parts lines={out.circuit.bom} />}
        <details class="pfold">
          <summary class="meta">Source</summary>
          <div class="code"><CodeBlock code={piece.body} language={languageNamed(kind.language)} /></div>
        </details>
        <Downloads files={files} failed={board !== null && !out?.circuit?.done} />
      </div>
    </div>
  );
}
