// A circuit piece (a code piece in `circuit`): the schematic its latest run drew, its checks, the parts list, the source
// folded under them and the run's files at the foot. The drawing is made from the piece's own script, so it is only ever an image:
// an SVG put into the page could run script there.
import type { BenchPiece, CircuitBomLine, PieceKind } from '../../../api/types';
import { CodeBlock } from '../../../highlight/CodeBlock';
import { languageNamed } from '../../../highlight/languages';
import { CircuitChecks } from './CircuitChecks';
import { footprintName, keptFiles, noSchematicText, type Kept } from './circuitFacts';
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

function Downloads({ files }: { files: Kept[] }) {
  if (!files.length) return null;
  return (
    <Foot say={<span class="meta">Download</span>}>
      {files.map((f) => <a key={f.file} class="btn sm" href={f.url} download={f.file}>{f.file}</a>)}
    </Foot>
  );
}

export function CircuitView({ piece, kind }: { piece: BenchPiece; kind: PieceKind }) {
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to write in it.</span></div>;
  const out = outputOf(piece);
  const files = keptFiles(out?.artifacts ?? []);
  const sheets = files.filter((f) => f.drawing);
  return (
    <div class="pbody bleed pcircuit">
      {sheets.length
        ? sheets.map((s) => <img key={s.file} class="pschematic" src={s.url} alt={`Schematic of ${piece.title}, ${s.file}`} />)
        : <p class="mview-none meta">{noSchematicText(piece.last_run !== null, out)}</p>}
      <div class="ppad">
        {piece.last_run && <CircuitChecks out={out} />}
        {out?.circuit && <Parts lines={out.circuit.bom} />}
        <details class="pfold">
          <summary class="meta">Source</summary>
          <div class="code"><CodeBlock code={piece.body} language={languageNamed(kind.language)} /></div>
        </details>
        <Downloads files={files} />
      </div>
    </div>
  );
}
