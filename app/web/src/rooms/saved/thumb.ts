// What a saved piece's row shows above its title, chosen by its kind's data and what the piece holds, never by its name:
// an image file's link, a model's GLB from its latest run, a diagram's source, a chart's data, else a tile with the kind's icon (a kind
// the rules don't list, or a model or image with nothing to show yet, is a tile too).
import type { BenchPiece, PieceKind } from '../../api/types';
import { chartOf } from '../workshop/pieces/chart';
import { artifactNamed, GLB, isModel, outputOf } from '../workshop/pieces/modelFacts';

export type Thumb =
  | { is: 'model'; url: string; runId: number }
  | { is: 'diagram'; body: string }
  | { is: 'chart'; body: string }
  | { is: 'image'; url: string }
  | { is: 'glyph' };

export function thumbOf(piece: BenchPiece, kind: PieceKind | undefined): Thumb {
  if (piece.file?.image && piece.file.url) return { is: 'image', url: piece.file.url };
  if (kind && isModel(kind)) {
    const out = outputOf(piece);
    const glb = out ? artifactNamed(out, GLB) : null;
    if (glb?.url && piece.last_run) return { is: 'model', url: glb.url, runId: piece.last_run.run_id };
  }
  if (kind?.format === 'diagram' && piece.body.trim()) return { is: 'diagram', body: piece.body };
  if (kind?.format === 'chart' && chartOf(piece.body)) return { is: 'chart', body: piece.body };
  return { is: 'glyph' };
}
