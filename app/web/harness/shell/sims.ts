// The model pieces' simulation, `?sim=real|pass|older|unreadable`, with the numbers a real run reported: `real` is that
// run, a study under its minimum and one skipped; `pass` asks less of the solved one; `older` puts the piece one version
// past the run; `unreadable` is a run whose study section could not be read.
const solved = (min: number) => ({
  part: 'part', material: 'PETG', safety_factor_low: 1.78, safety_factor_high: 2.136, min_safety_factor: min,
  peak_von_mises_mpa: 14.044, max_deflection_mm: 3.43371, stress_view: 'stress_part.glb',
});

const SKIPPED = {
  part: 'cube', material: 'PETG', skip_reason: 'too_large',
  detail: 'the mesh at 8.32 mm has 2048 nodes, over the 10 a study may solve; give a larger mesh_mm or study a smaller part',
};

function simulation(min: number, studies: object[] | null) {
  const check = { name: 'fea_safety_factor:part', actual: 1.78, op: '>=', target: min, tolerance: 0, rests_on: [], verdict: 1.78 >= min ? 'pass' : 'fail' };
  return {
    profile: 'fea', studies,
    run: {
      run_id: 8, piece_version: 1, started_at: '2026-12-20T10:22:00Z', finished_at: '2026-12-20T10:23:00Z',
      run_output: {
        run_outcome: 'ran', exit_code: 0, stdout: '', stderr: '', output_cut: false, files: {}, files_left_out: [], circuit: null,
        artifacts: [{ name: 'out/stress_part.glb', media_type: 'model/gltf-binary', size_bytes: 9000, url: '/harness/model.glb' }],
        report: { unit: 'mm', parts: [], triangles: 32, checks: studies ? [check] : [], overlaps: [], overlap_parts_skipped: 0, print: null },
      },
    },
  };
}

export function simulated(name: string | null): object {
  if (name === 'real') return { simulations: [simulation(2, [solved(2), SKIPPED])] };
  if (name === 'pass') return { simulations: [simulation(1.5, [solved(1.5)])] };
  if (name === 'older') return { piece_version: 2, simulations: [simulation(2, [solved(2)])] };
  if (name === 'unreadable') return { simulations: [simulation(2, null)] };
  return {};
}
