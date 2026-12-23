// Dragging a piece of the screen with a finger or pointer. The piece follows by a transform from wherever the layout
// now puts it, so a change from her in the middle of a drag moves the slots under it and not the piece in the hand. The
// listeners are the window's: a keyed re-order moves the piece's element, which drops its pointer capture.
import { signal } from '@preact/signals';
import { measure } from '../rooms/workshop/pieces/flip';
import { reduced } from '../shell/motion';
import { moveOnto, say, touched } from './arrange';

/** The piece in the hand, or on its way to the server: the grid's motion leaves it alone. */
export const lifted = signal<number | null>(null);

const SLOP_PX = 8;
const SETTLE_MS = 320;

interface Held {
  id: number;
  grid: HTMLElement;
  pointer: number;
  from: { x: number; y: number };
  grab: { x: number; y: number };
  at: { x: number; y: number };
  moved: boolean;
}

let held: Held | null = null;
/** Set by the release of a drag, so the click that follows it picks nothing up. */
let dragged = false;

const elementOf = (grid: HTMLElement, id: number) => grid.querySelector<HTMLElement>(`:scope > [data-piece="${id}"]`);

/** Puts the piece in the hand back under it, after the grid was laid out again. */
export function follow(): void {
  if (!held?.moved) return;
  const el = elementOf(held.grid, held.id);
  if (!el) {
    cancel();
    say('She took that piece off the screen.');
    return;
  }
  el.style.transform = `translate(${held.at.x - el.offsetLeft}px, ${held.at.y - el.offsetTop}px)`;
  el.dataset.lifted = '';
}

/** Lets the piece go to the slot the layout gives it. */
function settle(grid: HTMLElement, id: number): void {
  const el = elementOf(grid, id);
  lifted.value = null;
  if (!el) return;
  const from = el.style.transform;
  el.style.transform = '';
  delete el.dataset.lifted;
  if (from && !reduced()) el.animate([{ transform: from }, { transform: 'none' }], { duration: SETTLE_MS, easing: 'ease-out' });
}

function stop(): Held | null {
  const was = held;
  held = null;
  removeEventListener('pointermove', move);
  removeEventListener('pointerup', up);
  removeEventListener('pointercancel', cancel);
  return was;
}

/** Drops a drag, the piece going back to its slot. */
export function cancel(): void {
  const was = stop();
  if (was?.moved) settle(was.grid, was.id);
}

function move(e: PointerEvent): void {
  if (!held || e.pointerId !== held.pointer) return;
  if (!held.moved && Math.hypot(e.clientX - held.from.x, e.clientY - held.from.y) < SLOP_PX) return;
  held.moved = true;
  lifted.value = held.id;
  const box = held.grid.getBoundingClientRect();
  held.at = { x: e.clientX - box.left - held.grab.x, y: e.clientY - box.top - held.grab.y };
  touched();
  follow();
}

/** The piece whose slot is under the pointer, other than the one in the hand. */
function under(was: Held, e: PointerEvent): number | null {
  const box = was.grid.getBoundingClientRect();
  const x = e.clientX - box.left;
  const y = e.clientY - box.top;
  for (const [id, b] of measure(was.grid))
    if (id !== was.id && x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) return id;
  return null;
}

function up(e: PointerEvent): void {
  if (!held || e.pointerId !== held.pointer) return;
  const was = stop()!;
  if (!was.moved) return;
  dragged = true;
  setTimeout(() => (dragged = false), 0);
  const onto = under(was, e);
  if (onto === null) settle(was.grid, was.id);
  else void moveOnto(was.id, onto).then(() => settle(was.grid, was.id));
}

export function grab(e: PointerEvent, id: number): void {
  const el = (e.currentTarget as HTMLElement).closest<HTMLElement>('[data-piece]');
  if (e.button !== 0 || held || lifted.value !== null || !el?.parentElement) return;
  const box = el.getBoundingClientRect();
  held = { id, grid: el.parentElement, pointer: e.pointerId, from: { x: e.clientX, y: e.clientY },
    grab: { x: e.clientX - box.left, y: e.clientY - box.top }, at: { x: el.offsetLeft, y: el.offsetTop }, moved: false };
  addEventListener('pointermove', move);
  addEventListener('pointerup', up);
  addEventListener('pointercancel', cancel);
}

export const wasDrag = () => dragged;
