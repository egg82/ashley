// What a circuit piece's latest run gave, read for the page: its drawn sheets, the files to download and how the parts
// list reads.
import type { PieceKind, RunArtifact, RunOutput } from '../../../api/types';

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
