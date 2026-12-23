// The model pieces' simulation, `?sim=real|pass|older|unreadable`, with the numbers a real run reported: `real` is that
// run, a study under its minimum and one skipped; `pass` asks less of the solved one; `older` puts the piece one version
// past the run; `unreadable` is a run whose study section could not be read.
// `?sim=motion|clear|nogap|both|motionolder|motionunreadable` are motion runs, as the app reads what the CAD image
// reported: `motion` a lid that hits a post on its way, a drawer that overlaps its rail as drawn and two skipped;
// `clear` a drawer that hits nothing; `nogap` one whose gap was not measured in time; `both` adds the weak-points run.
const solved = (min: number) => ({
  part: 'part', material: 'PETG', safety_factor_low: 1.78, safety_factor_high: 2.136, min_safety_factor: min,
  peak_von_mises_mpa: 14.044, max_deflection_mm: 3.43371, stress_view: 'stress_part.glb',
});

const SKIPPED = {
  part: 'cube', material: 'PETG', skip_reason: 'too_large',
  detail: 'the mesh at 8.32 mm has 2048 nodes, over the 10 a study may solve; give a larger mesh_mm or study a smaller part',
};

const hit = (a: string, b: string, from_share: number, to_share: number, as_drawn: boolean) => ({ a, b, from_share, to_share, as_drawn });
const LID = { motion: 'open', hits: [hit('lid', 'post', 0.4444, 0.5556, false)], gap: { a: 'lid', b: 'drawer', gap_mm: 18, at_share: 0 } };
const PULL = { motion: 'pull', hits: [hit('drawer', 'rail', 0, 0.625, true)], gap: { a: 'lid', b: 'drawer', gap_mm: 18, at_share: 0 } };
const SLIDE = { motion: 'slide', hits: [], gap: { a: 'drawer', b: 'rail', gap_mm: 8, at_share: 0 } };
const LIFT = { motion: 'lift', hits: [], gap: null };
const UNMOVED = [
  { motion: 'fine', skip_reason: 'too_many_steps', detail: '2000 steps are over the 1440 a motion may take here' },
  {
    motion: 'raise', skip_reason: 'over_time',
    detail: "the 2 s the run's motions have ran out with 371 of 1441 positions looked at, so none of it is reported; give fewer steps or simpler parts",
  },
];

function run(run_id: number, checks: object[]) {
  return {
    run_id, piece_version: 1, started_at: '2026-12-20T10:22:00Z', finished_at: '2026-12-20T10:23:00Z',
    run_output: {
      run_outcome: 'ran', exit_code: 0, stdout: '', stderr: '', output_cut: false, files: {}, files_left_out: [], circuit: null,
      artifacts: [{ name: 'out/stress_part.glb', media_type: 'model/gltf-binary', size_bytes: 9000, url: '/harness/model.glb' }],
      report: { unit: 'mm', parts: [], triangles: 32, checks, overlaps: [], overlap_parts_skipped: 0, print: null },
    },
  };
}

function simulation(min: number, studies: object[] | null) {
  const check = { name: 'fea_safety_factor:part', actual: 1.78, op: '>=', target: min, tolerance: 0, rests_on: [], verdict: 1.78 >= min ? 'pass' : 'fail' };
  return { profile: 'fea', studies, run: run(8, studies ? [check] : []) };
}

function motion(motions: { motion: string; hits?: object[] }[] | null) {
  const checks = (motions ?? []).flatMap((m) => (m.hits ? [{
    name: `motion_overlap:${m.motion}`, actual: m.hits.length ? 31.999999999999996 : 0, op: '==', target: 0, tolerance: 0,
    rests_on: [], verdict: m.hits.length ? 'fail' : 'pass',
  }] : []));
  return { profile: 'motion', motions, run: run(9, checks) };
}

export function simulated(name: string | null): object {
  if (name === 'real') return { simulations: [simulation(2, [solved(2), SKIPPED])] };
  if (name === 'pass') return { simulations: [simulation(1.5, [solved(1.5)])] };
  if (name === 'older') return { piece_version: 2, simulations: [simulation(2, [solved(2)])] };
  if (name === 'unreadable') return { simulations: [simulation(2, null)] };
  if (name === 'motion') return { simulations: [motion([LID, PULL, ...UNMOVED])] };
  if (name === 'clear') return { simulations: [motion([SLIDE])] };
  if (name === 'nogap') return { simulations: [motion([LIFT])] };
  if (name === 'both') return { simulations: [simulation(2, [solved(2), SKIPPED]), motion([LID, SLIDE])] };
  if (name === 'motionolder') return { piece_version: 2, simulations: [motion([SLIDE])] };
  if (name === 'motionunreadable') return { simulations: [motion(null)] };
  return {};
}
