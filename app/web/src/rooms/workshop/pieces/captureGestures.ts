// Pointers on a capture's plot: one drags the window along, two pinch it, a wheel held with Ctrl zooms it and a sideways
// one moves it, and a press that goes nowhere is a tap.
import { useRef } from 'preact/hooks';

/** How far a press may wander and still be a tap. */
const SLOP = 6;

export interface Moves {
  /** `by` pixels along. */
  drag: (by: number) => void;
  /** Made `by` times as long about the pixel `at`. */
  zoom: (by: number, at: number) => void;
  tap: (x: number, y: number, touch: boolean) => void;
}

const middle = (all: { x: number }[]) => all.reduce((sum, p) => sum + p.x, 0) / all.length;
const apart = (all: { x: number; y: number }[]) => (all.length < 2 ? 0 : Math.max(24, Math.hypot(all[0]!.x - all[1]!.x, all[0]!.y - all[1]!.y)));

export function useGestures({ drag, zoom, tap }: Moves) {
  const down = useRef(new Map<number, { x: number; y: number }>());
  /** Where the press began; null once it is a drag or a pinch. */
  const press = useRef<{ x: number; y: number } | null>(null);
  const at = (e: MouseEvent) => {
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    return { x: e.clientX - box.left, y: e.clientY - box.top };
  };
  const off = (e: PointerEvent) => { down.current.delete(e.pointerId); };
  return {
    onPointerDown(e: PointerEvent) {
      if (e.button !== 0) return;
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
      down.current.set(e.pointerId, at(e));
      press.current = down.current.size === 1 ? at(e) : null;
    },
    onPointerMove(e: PointerEvent) {
      if (!down.current.has(e.pointerId)) return;
      const to = at(e);
      if (press.current && Math.hypot(to.x - press.current.x, to.y - press.current.y) <= SLOP) return;
      press.current = null;
      const before = [...down.current.values()];
      down.current.set(e.pointerId, to);
      const after = [...down.current.values()];
      if (before.length > 1) zoom(apart(before) / apart(after), middle(after));
      drag(middle(before) - middle(after));
    },
    onPointerUp(e: PointerEvent) {
      const tapped = press.current && down.current.has(e.pointerId);
      off(e);
      press.current = null;
      if (tapped) tap(at(e).x, at(e).y, e.pointerType !== 'mouse');
    },
    onPointerCancel(e: PointerEvent) { off(e); press.current = null; },
    onWheel(e: WheelEvent) {
      if (e.ctrlKey) zoom(Math.exp(e.deltaY * 0.01), at(e).x);
      else if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) drag(e.deltaX);
      else return;
      e.preventDefault();
    },
  };
}
