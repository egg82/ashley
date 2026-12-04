// The canvas's focus and what follows from it: the bench opens on the whole of it when it fits at a readable zoom, else
// focused on the piece changed last, framed with its neighbours; a person's new focus (a click, or a piece someone
// asked to see) pans the camera only as far as it takes to show the piece, at the zoom it has, or zooms in to where
// cards read when it is further out, so the piece opens; her bringing a piece up
// flies there at a zoom where cards read; pieces added after the first layout are marked as landing for a moment, so
// they fade in at the end of their link.
import { useEffect, useLayoutEffect, useRef, useState } from 'preact/hooks';
import type { BenchPiece } from '../../../api/types';
import { lookAt, openingFit, openingZoom, revealed, type Cam, type Inset, type View } from '../model/camera';
import { minZoom, READ_ZOOM, shotWants } from '../model/fold';
import { foldDistance } from '../model/mindmap';
import type { Camera } from './useCamera';
import type { Box } from '../model/mindmap';
import { GOAL_BOX, type Placement } from './usePlacement';
import { focusAsk } from './state';
import { talkState } from '../model/talk';

/** How long a piece just added is marked as landing (its fade, then her brass edge). */
const LANDING_MS = 2000;

export function latest(cards: readonly BenchPiece[]): number | null {
  return cards.reduce<BenchPiece | null>((a, p) => (!a || p.changed_by > a.changed_by ? p : a), null)?.id ?? null;
}

/** The camera at zoom `z` that shows piece `id` with its neighbours and the goal when they fit inside `inset`, else the
 *  neighbours alone, with the pieces her turn `kept` framed together first unless a `person` chose it. When the bench is
 *  opening (`open`), it prefers the goal to the neighbours: the piece and the goal, else the whole piece leaning toward
 *  the goal. */
export function shotOf(id: number, place: Placement, view: View, z: number, why: 'open' | 'turn' | 'person', inset: Inset,
                       kept: ReadonlySet<number> = new Set()): Cam | null {
  const s = wantsOf(id, place, why, kept);
  return s && lookAt(s.wants, s.box, view, z, inset);
}

/** What the camera tries to show for piece `id`, in order, and the piece's own box. */
function wantsOf(id: number, place: Placement, why: 'open' | 'turn' | 'person', kept: ReadonlySet<number>): { wants: Box[][]; box: Box } | null {
  const box = place.boxes.get(id);
  if (!box) return null;
  const hops = foldDistance(id, place.links);
  const near = [...place.boxes].filter(([p]) => (hops.get(p) ?? Infinity) <= 1).map(([, b]) => b);
  const rank = (p: number) => place.cards.find((c) => c.id === p)?.changed_by ?? 0;
  return { wants: shotWants(why, { kept, links: place.links, boxes: place.boxes, rank, goal: GOAL_BOX, focus: box, near }), box };
}

/** The camera that shows piece `id` for the bench screen. A person's focus keeps the zoom the camera has (or zooms in to
 *  where cards read) and pans only when the piece is not wholly on screen. The bench opening and her turn want cards that read, so they keep the zoom only
 *  when it is at least 1 (the opening never keeps it). */
function shot(id: number, place: Placement, camera: Camera, why: 'open' | 'turn' | 'person', kept: ReadonlySet<number>, inset: Inset): Cam | null {
  if (why === 'person') {
    const s = wantsOf(id, place, why, kept);
    return s && revealed(camera.cam, camera.view, s.wants, s.box, inset, READ_ZOOM);
  }
  const z = camera.cam.z >= 1 && why !== 'open' ? camera.cam.z : openingZoom(camera.view);
  return shotOf(id, place, camera.view, z, why, inset, kept);
}

export interface Focus {
  focus: number | null;
  setFocus(id: number): void;
  landing: ReadonlySet<number>;
}

export function useFocus(place: Placement, camera: Camera, kept: ReadonlySet<number>, inset: Inset): Focus {
  const [focus, setFocusState] = useState<number | null>(null);
  const [landing, setLanding] = useState<ReadonlySet<number>>(new Set());
  const known = useRef<Set<number> | null>(null);
  const overview = useRef(false);
  const settled = useRef(false);
  const laid = place.boxes.size > 0 && camera.view.w > 0;
  const shown = focus !== null && place.boxes.has(focus) ? focus : latest(place.cards.filter((p) => place.boxes.has(p.id)));
  useLayoutEffect(() => {
    if (!laid || known.current) return;
    known.current = new Set(place.boxes.keys());
    setFocusState(shown);
    const boxes = [...place.boxes.values()];
    const whole = openingFit([GOAL_BOX, ...boxes], camera.view, minZoom(boxes), inset);
    overview.current = whole !== null;
    const s = whole ?? (shown === null ? null : shot(shown, place, camera, 'open', kept, inset));
    if (s) camera.jump(s);
  }, [laid]);
  useEffect(() => {
    if (!known.current) return;
    const fresh = [...place.boxes.keys()].filter((id) => !known.current!.has(id));
    if (!fresh.length) return;
    fresh.forEach((id) => known.current!.add(id));
    setLanding((was) => new Set([...was, ...fresh]));
    setTimeout(() => setLanding((was) => new Set([...was].filter((id) => !fresh.includes(id)))), LANDING_MS);
  }, [place.boxes]);
  const setFocus = (id: number) => {
    setFocusState(id);
    const s = shot(id, place, camera, 'person', kept, inset);
    if (s) camera.fly(s);
  };
  // What her earlier turns kept arrives with the talk's history: on a bench that opened on the whole of it, that is not
  // a turn to fly to; the next change is.
  const keptKey = [...kept].sort().join();
  const keptWas = useRef(keptKey);
  const talked = talkState.value === 'ready';
  useEffect(() => {
    if (!talked || !known.current) return;
    const history = !settled.current;
    settled.current = true;
    if (keptKey === keptWas.current || (history && overview.current)) { keptWas.current = keptKey; return; }
    keptWas.current = keptKey;
    const s = kept.size && shown !== null ? shot(shown, place, camera, 'turn', kept, inset) : null;
    if (s) camera.fly(s);
  }, [keptKey, talked]);
  const asked = focusAsk.value;
  useEffect(() => {
    if (asked === null) return;
    focusAsk.value = null;
    setFocus(asked);
  }, [asked]);
  return { focus: shown, setFocus, landing };
}
