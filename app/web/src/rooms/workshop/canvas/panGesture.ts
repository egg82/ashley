// A drag on the canvas's background. Each move goes to `live` (the caller draws it without rendering); the release goes
// to `end` once, with where the camera ended up, for the caller to commit.
import { panBy, type Cam } from '../model/camera.ts';

export function panGesture(el: HTMLElement, e: PointerEvent, from: Cam, live: (c: Cam) => void, end: (c: Cam) => void): void {
  if (e.button !== 0) return;
  el.setPointerCapture(e.pointerId);
  let cam = from;
  let last = { x: e.clientX, y: e.clientY };
  const move = (ev: PointerEvent) => {
    cam = panBy(cam, { x: ev.clientX - last.x, y: ev.clientY - last.y });
    last = { x: ev.clientX, y: ev.clientY };
    live(cam);
  };
  const up = () => {
    el.removeEventListener('pointermove', move as EventListener);
    el.removeEventListener('pointerup', up);
    el.removeEventListener('pointercancel', up);
    end(cam);
  };
  el.addEventListener('pointermove', move as EventListener);
  el.addEventListener('pointerup', up);
  el.addEventListener('pointercancel', up);
}
