import type { PieceKind } from '../../../api/types';
import { Stroke } from '../../../shell/frame/Icon';
import { iconOf } from './kindIcons';

export function KindIcon({ kind }: { kind: PieceKind | undefined }) {
  return <Stroke d={iconOf(kind)} />;
}
