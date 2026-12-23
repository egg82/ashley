// A household camera on a project (`model/camera.ts`): its live feed where it gives one (`camera/connect.ts`), else a still
// that is asked for again. Read only while the card is on screen, the page visible and the card not under its own large
// view: leaving any of these closes the feed.
// A look draws no camera.
import type { RefObject } from 'preact';
import { useContext, useEffect, useRef, useState } from 'preact/hooks';
import { pieceCamera, pieceFeed, type CameraShown } from '../../../api/cameras';
import type { BenchPiece } from '../../../api/types';
import { connect } from '../../../camera/connect';
import { watchCamera } from '../model/camera';
import { Covered, Photographed } from './plan';

const SAID: Partial<Record<CameraShown['state'], string>> = {
  gone: "This camera isn't there.",
  unreachable: "Can't reach the camera right now. Trying again.",
  no_picture: 'This camera gives no picture right now.',
};

const wait = (ms: number, signal: AbortSignal) => new Promise<void>((done) => {
  const timer = setTimeout(done, ms);
  signal.addEventListener('abort', () => { clearTimeout(timer); done(); }, { once: true });
});

/** Whether `box` is on screen now, on a page that is visible. */
function useOnScreen(box: RefObject<HTMLElement>): boolean {
  const [inView, setInView] = useState(false);
  const [visible, setVisible] = useState(() => document.visibilityState === 'visible');
  useEffect(() => {
    const watch = new IntersectionObserver((entries) => setInView(entries[entries.length - 1]!.isIntersecting));
    watch.observe(box.current!);
    const moved = () => setVisible(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', moved);
    return () => { watch.disconnect(); document.removeEventListener('visibilitychange', moved); };
  }, []);
  return inView && visible;
}

function Camera({ bench, piece }: { bench: number; piece: BenchPiece }) {
  const box = useRef<HTMLDivElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const onScreen = useOnScreen(box);
  const on = !useContext(Covered) && onScreen;
  const feeding = useRef(false);
  const [shown, setShown] = useState<CameraShown | null>(null);
  const [playing, setPlaying] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const failed = useRef(false);
  const latest = useRef<CameraShown | null>(null);
  useEffect(() => {
    if (!on) return;
    const stop = new AbortController();
    void watchCamera((signal) => pieceCamera(bench, piece.id, signal), (got) => {
      latest.current = got;
      setShown(got);
      if (failed.current) {
        failed.current = false;
        setAttempt((a) => a + 1);
      }
    }, wait, stop.signal, () => feeding.current);
    return () => stop.abort();
  }, [on, piece.id, piece.body]);
  const live = on && shown?.state === 'live';
  useEffect(() => {
    setPlaying(false);
    feeding.current = false;
    if (!live || !video.current) return;
    const { ice_servers, data_channel = null } = latest.current!;
    return connect(pieceFeed(bench, piece.id), '', { ice_servers, data_channel }, video.current, () => {
      failed.current = true;
      feeding.current = false;
      setPlaying(false);
    }).close;
  }, [live, attempt, piece.body]);
  const state = shown?.state;
  const said = state && SAID[state];
  return (
    <div class="pbody bleed camera" ref={box} data-state={state ?? 'loading'}>
      {!shown && <div class="cam-piece"><p class="cam-piece-note">Connecting to the camera…</p></div>}
      {state === 'live' && (
        <div class="cam-piece">
          <video ref={video} muted playsInline autoPlay aria-label={`Live camera: ${shown!.title}`} onPlaying={() => { feeding.current = true; setPlaying(true); }} />
          {!playing && <p class="cam-piece-note">Connecting to the camera…</p>}
        </div>
      )}
      {state === 'still' && <div class="cam-piece"><img src={shown!.picture!} alt={`Camera: ${shown!.title}`} /></div>}
      {(said || state === 'still') && <div class="ppad"><span class="meta">{said ?? `${shown!.title} · still picture`}</span></div>}
      {state === 'live' && <div class="ppad"><span class="meta">{shown!.title} · live</span></div>}
    </div>
  );
}

export function CameraView({ bench, piece }: { bench: number; piece: BenchPiece }) {
  if (useContext(Photographed)) return <div class="pbody"><span class="meta">A live camera, which a look does not draw.</span></div>;
  return <Camera bench={bench} piece={piece} />;
}
