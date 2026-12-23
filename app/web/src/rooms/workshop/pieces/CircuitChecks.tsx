// A circuit run's checks, judged by the app from the readout: whether it passed, the electrical rules it broke (errors
// shown, warnings folded), where the drawing differs from the script, the SPICE values, and the board when it asked for one.
// Drawn as a model run's are.
import type { RunCircuit, RunOutput } from '../../../api/types';
import { BoardChecks } from './BoardChecks';
import { circuitTally, noReadoutText, schematicDone, schematicVerdict, spiceRows, splitRules, type SpiceRow } from './circuitFacts';
import { Rule } from './RuleRow';

function Value({ row }: { row: SpiceRow }) {
  return (
    <li class="mcheck" data-verdict={row.failed ? 'fail' : undefined}>
      <span class="mcheck-v">SPICE</span>
      <span class="mcheck-name">{row.name}</span>
      <span class="mcheck-num num">{row.text}</span>
    </li>
  );
}

function Readout({ circuit }: { circuit: RunCircuit }) {
  const { errors, others } = splitRules(circuit.erc_rules);
  const spice = circuit.spice;
  const sum = circuitTally(circuit);
  const differs = circuit.not_done.includes('connectivity');
  return (
    <div class="mchecks">
      <p class="cverdict" data-done={schematicDone(circuit)}>{schematicVerdict(circuit)}</p>
      {(errors.length > 0 || differs) && (
        <ul>
          {errors.map((r) => <Rule key={r.rule} rule={r} />)}
          {differs && (
            <li class="mcheck" data-verdict="fail">
              <span class="mcheck-v">error</span>
              <span class="mcheck-name">The drawing differs from the script</span>
              <span class="mcheck-num num">{circuit.nets} nets</span>
              <span class="mcheck-on meta">{circuit.only_in_script} only in the script, {circuit.only_in_schematic} only in the drawing</span>
            </li>
          )}
        </ul>
      )}
      {others.length > 0 ? (
        <details class="pfold">
          <summary class="meta">{sum}</summary>
          <ul>{others.map((r) => <Rule key={`${r.severity} ${r.rule}`} rule={r} />)}</ul>
        </details>
      ) : (
        <p class="mchecks-sum meta">{sum}</p>
      )}
      {spice && (
        <>
          <p class="mchecks-sum meta">SPICE, {spice.analysis}</p>
          {spice.skip_reason && <p class="cwhy">Not simulated: no model for {spice.unmodelled.join(', ')}.</p>}
          <ul>{spiceRows(spice).map((row) => <Value key={row.name} row={row} />)}</ul>
          {spice.errors.map((e) => <p key={e} class="cwhy meta">{e}</p>)}
        </>
      )}
      {circuit.board && <BoardChecks board={circuit.board} />}
    </div>
  );
}

export function CircuitChecks({ out }: { out: RunOutput | null }) {
  if (out?.circuit) return <Readout circuit={out.circuit} />;
  return <p class="meta">{noReadoutText(out)}</p>;
}
