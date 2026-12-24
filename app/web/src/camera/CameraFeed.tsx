// A camera's live feed as a card over the screen (`card.ts`): it slides in, plays muted, says "The camera did not answer"
// when the connection fails, and goes by a swipe, its close button, or on its own when its time is up. A still picture from
// a camera is the same card with the picture where the video is. The card is never blank: until the video plays or the
// picture loads it says what it is waiting for, and after a failure what did not arrive.
import { createPortal } from 'preact/compat';
import { useEffect, useRef, useState } from 'preact/hooks';
import type { Card } from './card';
import { useInterruptSlot } from './slot';
import { causeLine } from './cause';
import { hour, locale } from '../household/format';
import { flicked, swiped } from './swipe';

const STILL = { now: 'Still picture', recorded: 'Recorded earlier' };

export function CameraFeed({ card }: { card: Card }) {
  const shown = card.showing.value;
  const video = useRef<HTMLVideoElement>(null);
  const from = useRef<number | null>(null);
  const [drag, setDrag] = useState(0);
  const [leaving, setLeaving] = useState(false);
  const slot = useInterruptSlot();
  // a slot that says `top` is laid out over a list (the Pocket, a narrow Desk): the card goes up, not sideways
  const top = slot?.getAttribute('data-interrupt') === 'top';
  const title = shown?.feed.camera_title;
  const picture = shown?.feed.picture ?? null;
  const src = card.pictureSrc();
  const cause = shown ? causeLine(shown.feed.raised_by, shown.feed.raised_at, (when) => when.toLocaleTimeString(locale(), { hour: hour(), minute: '2-digit' })) : null;
  // the cause's time is when it was put up, which beside a recording would read as when it was recorded
  const why = picture === 'recorded' ? STILL.recorded : [picture && STILL[picture], cause].filter(Boolean).join(' · ');
  // one connection per feed shown (a phase change is not a new feed); a card moved to another slot is a new video element
  useEffect(() => (title && video.current ? card.open(video.current).close : undefined), [title, slot, picture]);
  if (!shown) return null;
  const away = (): void => {
    if (top && document.documentElement.dataset.motion !== 'reduced') setLeaving(true);
    else card.dismiss();
  };
  const release = (): void => {
    from.current = null;
    if (top ? flicked(drag) : swiped(drag)) away();
    setDrag(0);
  };
  const dragged = top ? { transform: `translateY(${Math.min(drag, 0)}px)`, opacity: 1 - Math.min(-drag / 160, 0.6) }
    : { transform: `translateX(${drag}px)`, opacity: 1 - Math.min(Math.abs(drag) / 300, 0.6) };
  const view = (
    <aside class={`cam-feed${leaving ? ' leaving' : ''}`} role="region" aria-label={`${picture ? 'Picture from' : 'Live camera:'} ${shown.feed.camera_title}`}
      style={drag && !leaving ? dragged : undefined}
      onAnimationEnd={leaving ? card.dismiss : undefined}
      onPointerDown={(e) => { from.current = top ? e.clientY : e.clientX; }}
      onPointerMove={(e) => { if (from.current !== null) setDrag((top ? e.clientY : e.clientX) - from.current); }}
      onPointerUp={release} onPointerCancel={release}>
      <header class="cam-head">
        <span class="cam-title">
          {shown.feed.camera_title}
          {why && <span class="cam-why">{why}</span>}
        </span>
        <button class="btn sm ghost" type="button" aria-label={picture ? 'Dismiss the picture' : 'Dismiss the camera'} onClick={away}>✕<span class="cam-away"> Put away</span></button>
      </header>
      <div class="cam-view" data-phase={shown.phase}>
        {src
          ? <img key={src} src={src} alt="" draggable={false} onLoad={card.playing} onError={card.failed} />
          : <video ref={video} muted playsInline autoPlay onPlaying={card.playing} />}
        {shown.phase === 'connecting' && <p class="cam-note">{picture ? 'Loading the picture…' : 'Connecting to the camera…'}</p>}
        {shown.phase === 'failed' && <p class="cam-note cam-failed">{picture ? 'The picture did not load.' : 'The camera did not answer.'}</p>}
      </div>
    </aside>
  );
  return slot ? createPortal(view, slot) : view;
}
