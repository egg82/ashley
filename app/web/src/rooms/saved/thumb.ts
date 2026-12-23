// What a saved piece's row shows above its title, chosen by its kind's data and what the piece holds, never by its name:
// an image file's link, a model's GLB from its latest run, a diagram's source, a chart's data, a checklist's items, a text file's link, else the first of what
// it says (`peek.ts`). A kind the rules don't list, or a piece with nothing to show yet, is a tile with the kind's icon.
import type { BenchPiece, PieceKind } from '../../api/types';
import { chartOf } from '../workshop/pieces/chart';
import { itemsOf } from '../workshop/pieces/checklist';
import { artifactNamed, GLB, isModel, outputOf } from '../workshop/pieces/modelFacts';
import { shownAs, type Shown } from '../workshop/pieces/textFile';
import { peekOf, type Peek } from './peek';

export type Thumb =
  | { is: 'model'; url: string; runId: number }
  | { is: 'diagram'; body: string }
  | { is: 'chart'; body: string }
  | { is: 'checklist'; body: string }
  | { is: 'image'; url: string }
  | { is: 'file'; url: string; shown: Shown; key: string }
  | Peek
  | { is: 'glyph' };

export function thumbOf(piece: BenchPiece, kind: PieceKind | undefined): Thumb {
  if (piece.file?.image && piece.file.url) return { is: 'image', url: piece.file.url };
  if (kind && isModel(kind)) {
    const out = outputOf(piece);
    const glb = out ? artifactNamed(out, GLB) : null;
    if (glb?.url && piece.last_run) return { is: 'model', url: glb.url, runId: piece.last_run.run_id };
  }
  if (kind?.format === 'diagram' && piece.body.trim()) return { is: 'diagram', body: piece.body };
  if (kind?.format === 'checklist' && itemsOf(piece.body)?.length) return { is: 'checklist', body: piece.body };
  if (kind?.format === 'chart' && chartOf(piece.body)) return { is: 'chart', body: piece.body };
  if (kind?.format === 'interactive') return { is: 'glyph' };
  if (piece.file) {
    const shown = piece.file.url ? shownAs(piece.file.media_type, piece.file.name) : null;
    return shown && shown.as !== 'pdf' && kind?.format === 'file'
      ? { is: 'file', url: piece.file.url!, shown, key: `${piece.id}:${piece.piece_version}` } : { is: 'glyph' };
  }
  return (kind && !isModel(kind) && peekOf(piece, kind)) || { is: 'glyph' };
}
