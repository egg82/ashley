// An image piece's picture: edge to edge, opening full size in a tab. While she has a region of it outlined
// (`piece.region_pointer`, fractions of the upright picture) the outline lies over it, drawn in the picture's own pixels
// and fitted as the picture is (`object-fit: contain`), so it holds at any size and aspect.
import { useState } from 'preact/hooks';
import type { BenchPiece } from '../../../api/types';
import { apply } from '../model/bench';
import { Foot } from './Status';

type Point = NonNullable<BenchPiece['region_pointer']>;

export function Picture({ url, name, region }: { url: string; name: string; region: Point | null }) {
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  return (
    <a class="pimage-link" href={url} target="_blank" rel="noopener noreferrer" aria-label={`Open ${name} full size`}>
      <img src={url} alt={name} loading="lazy" decoding="async"
        onLoad={(e) => setSize({ width: e.currentTarget.naturalWidth, height: e.currentTarget.naturalHeight })} />
      {region && size && (
        <svg class="pimage-region" viewBox={`0 0 ${size.width} ${size.height}`} aria-hidden="true">
          {['under', 'over'].map((layer) => (
            <rect key={layer} class={layer} x={region.x * size.width} y={region.y * size.height}
              width={region.w * size.width} height={region.h * size.height} />
          ))}
        </svg>
      )}
    </a>
  );
}

export function PointedFoot({ piece, closed }: { piece: BenchPiece; closed: boolean }) {
  return (
    <Foot say={<span class="meta">She points here</span>}>
      {!closed && (
        <button class="btn sm ghost" type="button"
          onClick={() => void apply({ type: 'clear_point', piece_id: piece.id, base_version: piece.piece_version })}>
          Clear highlight
        </button>
      )}
    </Foot>
  );
}
