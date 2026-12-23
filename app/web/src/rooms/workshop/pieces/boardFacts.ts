// The board a circuit run laid out, as words: what stopped it, what it was checked against and what is not known. A null
// is not known and is said so; it is never read as none.
import type { CircuitBoard, RunArtifact, RunOutput } from '../../../api/types';
import { numText } from './modelFacts.ts';

/** The board's 3D model, the one GLB a circuit run makes. */
export function boardModel(out: RunOutput): RunArtifact | null {
  return out.artifacts.find((a) => a.media_type === 'model/gltf-binary') ?? null;
}

/** The board in words, for whoever can't see the picture. */
export function boardText(b: CircuitBoard): string {
  return `A ${numText(b.width_mm)} × ${numText(b.height_mm)} mm board with ${b.copper_layers} copper layers and ${numText(b.track_mm)} mm tracks.`;
}

/** Why there is a board but no picture of it. */
export function noBoardPictureText(b: CircuitBoard, out: RunOutput): string {
  if (out.artifacts.some((a) => a.media_type === 'model/gltf-binary')) return "The board's 3D model can't be reached right now.";
  if (out.files_left_out.some((f) => f.endsWith('.glb'))) return "The board's 3D model was not kept.";
  return b.stopped_by ? 'The run made no 3D model of the board.' : 'No 3D model of the board came back.';
}

const STOPPED: Record<string, string> = {
  no_footprint: 'A part has no footprint',
  no_such_part: 'A part to place is not in the circuit',
  no_room: "The parts don't fit on the board",
  layout_failed: 'The board could not be laid out',
  router_failed: 'The router failed',
  router_timeout: 'The router ran out of time',
  not_checked: "KiCad's check of the board did not finish",
  unrouted: 'The board is not fully routed',
  export_failed: 'The files for the fab could not be made',
};

export function stoppedText(reason: string): string {
  return STOPPED[reason] ?? `The board was not finished (${reason})`;
}

const MINIMUM: Record<string, string> = {
  min_clearance: 'gap between copper',
  min_track_width: 'track width',
  min_via_diameter: 'via diameter',
  min_via_annular_width: 'copper ring around a via',
  min_through_hole_diameter: 'drilled hole',
  min_hole_clearance: 'gap from a hole to copper',
  min_hole_to_hole: 'gap between holes',
  min_copper_edge_clearance: 'gap from copper to the board edge',
};

/** A length to the nanometre, which is as finely as KiCad holds one: two minimums that differ never read the same. */
export function mmText(n: number): string {
  return `${Number(n.toFixed(6))} mm`;
}

/** Each minimum the board was checked at that is below KiCad's own, with both numbers. */
export function loweredTexts(b: CircuitBoard): string[] {
  return (b.lowered ?? []).map((m) => `Smallest ${MINIMUM[m.rule] ?? m.rule} allowed: ${mmText(m.used_mm)}. KiCad's own minimum is ${mmText(m.default_mm)}.`);
}

/** What the run did not find out about the board, each named. */
export function unknownTexts(b: CircuitBoard): string[] {
  return [
    ...(b.design_rules ? [] : ['design rules']),
    ...(b.parity ? [] : ["KiCad's comparison with the schematic"]),
    ...(b.unrouted === null ? ['unrouted connections'] : []),
    ...(b.schematic_only === null || b.board_only === null ? ['nets the board and the schematic disagree on'] : []),
    ...(b.lowered ? [] : ["which minimums are below KiCad's own"]),
  ];
}

export function boardTally(b: CircuitBoard): string {
  const of = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const checks = [b.design_rules, b.parity];
  const warnings = checks.reduce((sum, c) => sum + (c?.warning_count ?? 0), 0);
  return [
    ...(b.design_rules ? [of(b.design_rules.error_count, 'design rule error')] : []),
    ...(b.parity ? [`${of(b.parity.error_count, 'error')} against the schematic`] : []),
    ...(b.design_rules || b.parity ? [of(warnings, 'warning')] : []),
    ...(b.unrouted === null ? [] : [`${b.unrouted} unrouted`]),
  ].join(' · ');
}

/** The colour of the verdict: a pass that holds only for some fabs, or whose minimums are not known, is neither. */
export function boardTone(b: CircuitBoard): boolean | undefined {
  if (b.board_not_done.length) return false;
  return b.lowered?.length === 0 ? true : undefined;
}

export function boardVerdict(b: CircuitBoard): string {
  if (b.board_not_done.length) return 'The board did not pass the checks';
  if (b.lowered === null) return "The board passed the checks, but its minimums could not be compared with KiCad's own";
  return b.lowered.length ? "The board passed only with minimums below KiCad's own" : 'The board passed the checks';
}
