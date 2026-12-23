// What a circuit piece's latest run gave, read for the page: its drawn sheets, the files to download, how the parts
// list reads and what its checks found.
import type { CircuitErcRule, CircuitSpice, PieceKind, RunArtifact, RunCircuit, RunOutput } from '../../../api/types';

const REPORT = 'out/report.json';
/** The `language` of a kind whose pieces are circuits: its page is the schematic of the run, not the source. */
export const CIRCUIT_LANGUAGE = 'circuit';

export function isCircuit(kind: PieceKind): boolean {
  return kind.format === 'code' && kind.language === CIRCUIT_LANGUAGE;
}

export interface Kept {
  /** The name it was written under, which the KiCad files refer to each other by. */
  file: string;
  url: string;
  drawing: boolean;
}

/** The run's files a link reaches now, the drawn sheets first. */
export function keptFiles(artifacts: readonly RunArtifact[]): Kept[] {
  const got = artifacts.flatMap((a) => (a.url ? [{ file: a.name.split('/').at(-1)!, url: a.url, drawing: a.media_type === 'image/svg+xml' }] : []));
  return got.sort((a, b) => Number(b.drawing) - Number(a.drawing));
}

/** A footprint without its library's name. */
export function footprintName(footprint: string): string {
  return footprint.slice(footprint.indexOf(':') + 1);
}

/** Why there is no schematic to show. */
export function noSchematicText(ran: boolean, out: RunOutput | null): string {
  if (!ran) return 'Not run yet. Run it to see the schematic.';
  if (!out) return 'The last run left no result.';
  return out.run_outcome === 'ran' && out.exit_code === 0 ? 'The last run made no schematic.' : 'The last run did not finish, so there is no schematic.';
}

/** Why a run has no checks to show: none of these is a pass. */
export function noReadoutText(out: RunOutput | null): string {
  if (!out) return 'The last run left no result, so nothing was checked.';
  if (out.run_outcome !== 'ran' || out.exit_code !== 0) return 'The last run did not finish, so nothing was checked.';
  if (REPORT in out.files || out.files_left_out.includes(REPORT)) return "The last run's readout couldn't be read, so nothing was checked.";
  return 'The last run left no readout, so nothing was checked.';
}

/** Electrical errors apart from everything else the rules check counted. */
export function splitRules(rules: readonly CircuitErcRule[]): { errors: CircuitErcRule[]; others: CircuitErcRule[] } {
  return { errors: rules.filter((r) => r.severity === 'error'), others: rules.filter((r) => r.severity !== 'error') };
}

/** Whether everything but the board passed. The board has a verdict of its own, beside its own findings. */
export function schematicDone(c: RunCircuit): boolean {
  return c.not_done.every((why) => why === 'board');
}

export function schematicVerdict(c: RunCircuit): string {
  const passed = schematicDone(c);
  if (!c.board) return passed ? 'Passed the checks' : 'Did not pass the checks';
  return passed ? 'The schematic passed the checks' : 'The schematic did not pass the checks';
}

export function circuitTally(c: RunCircuit): string {
  const of = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;
  return `${of(c.erc_errors, 'electrical error')} · ${of(c.erc_warnings, 'warning')}`;
}

export interface SpiceRow {
  name: string;
  text: string;
  failed: boolean;
}

const FAILED: Record<string, string> = { no_value: 'no value', not_one_number: 'not one number' };

/** Each value asked for: the number with the unit the script gave it, or why it did not come back. */
export function spiceRows(spice: CircuitSpice): SpiceRow[] {
  const got = Object.entries(spice.numbers).map(([name, n]) => {
    const unit = spice.units[name];
    return { name, text: `${String(Number(n.toPrecision(4)))}${unit ? ` ${unit}` : ''}`, failed: false };
  });
  return [...got, ...Object.entries(spice.failed).map(([name, why]) => ({ name, text: FAILED[why] ?? why, failed: true }))];
}
