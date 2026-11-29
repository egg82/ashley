// Her face, filling its box, driven only by `input`. Until the face has drawn, and when the browser has no WebGL or
// the assets will not load, her mark stands in its place; `unreachable` always shows the grey mark.
import { useEffect, useRef, useState } from 'preact/hooks';
import { AshleyMark, type MarkState } from '../AshleyMark';
import { FACE } from './faceData';
import type { FaceInput } from './input';
import type { FaceView } from './scene';

/** Where the face's files are served, by version (`face.glb`, `hair.bin`). */
export const FACE_ASSETS = '/face/v1/';

type Phase = 'loading' | 'drawn' | 'failed';

const TIMES = {
  '--face-grow': `${FACE.transition.growMs}ms`,
  '--face-shrink': `${FACE.transition.shrinkMs}ms`,
  '--face-fade': `${FACE.transition.reducedFadeMs}ms`,
};

function markState(input: FaceInput): MarkState {
  if (input.pose === 'unreachable') return 'unreachable';
  return input.viseme !== null ? 'speaking' : input.pose;
}

export function Face({ input, assets = FACE_ASSETS, markSize = 96 }: { input: FaceInput; assets?: string; markSize?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const view = useRef<FaceView | null>(null);
  const latest = useRef(input);
  latest.current = input;
  const [phase, setPhase] = useState<Phase>('loading');
  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    let live = true;
    void import('./scene').then((s) => s.openFace(el, assets)).then(
      (v) => {
        if (!live) return v.dispose();
        view.current = v;
        v.set(latest.current);
        setPhase('drawn');
      },
      (e: unknown) => {
        console.warn('face failed', e instanceof Error ? e.message : e);
        if (live) setPhase('failed');
      },
    );
    return () => {
      live = false;
      view.current?.dispose();
      view.current = null;
    };
  }, [assets]);
  useEffect(() => view.current?.set(input), [input]);
  const face = phase === 'drawn' && input.pose !== 'unreachable';
  return (
    <div class="face" data-phase={phase} style={TIMES}>
      {!face && <div class="face-mark"><AshleyMark state={markState(input)} size={markSize} /></div>}
      <canvas
        ref={canvas}
        class="face-canvas"
        data-shown={face && input.visible ? '' : undefined}
        data-reduced={input.reduced ? '' : undefined}
        role="img"
        aria-label="Ashley's face"
        aria-hidden={!face || !input.visible}
      />
    </div>
  );
}
