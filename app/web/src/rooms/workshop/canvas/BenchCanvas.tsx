// The bench drawn as a mindmap: its title at the middle, each piece a card where the layout puts it (`usePlacement.ts`),
// the links between them as lines (`Links.tsx`), under a camera the person pans and zooms (`useCamera.ts`). The focus
// and its neighbours draw in full and the rest fold to chips, and past the zoom where a card's text would drop below
// 12 px everything is a chip (`model/fold.ts`). Dragging a piece pins it (`pinDrag.ts`); her lines sit beside the
// pieces they are about (`HerLines.tsx`).
import { useEffect, useLayoutEffect, useMemo, useRef } from 'preact/hooks';
import type { BenchDetail, WorkshopKinds } from '../../../api/types';
import { redock } from '../../../shell/her/dock';
import { apply, stamps } from '../model/bench';
import { under } from '../model/dropPin';
import { framing, onScreen, openingZoom, toBench, visibleBox, panTransform, zoomTransform, type Cam, type View } from '../model/camera';
import { groupDerived } from '../model/derived';
import { draftsOn } from '../model/drafts';
import { placeAsides } from '../model/aside';
import { drawnRect, formsOf, keptInView, lift, minZoom, supersededBy } from '../model/fold';
import { badgeText, type HerLine } from '../model/herLines';
import { talkPieceLines } from '../model/talk';
import { fullIndex, inOrder } from '../model/layout';
import { rootsOf, type Box } from '../model/mindmap';
import { cardWidth, placeOf } from '../model/placing';
import { AddPiece, Orphan } from '../pieces/AddPiece';
import { away, herAt, markStamps } from '../pieces/marks';
import type { PieceActions } from '../pieces/PieceCard';
import { CanvasCard } from './CanvasCard';
import type { Locate } from './drop';
import { Goal, Legend, Toolbar } from './Chrome';
import { insetFor, TALK_H, TOOLBAR_H } from './inset';
import { useHerLines } from './HerLines';
import { Links } from './Links';
import { dragging, pending } from './state';
import { useCamera } from './useCamera';
import { useFocus } from './useFocus';
import { useSlotGlide } from './useSlotGlide';
import { useShown } from './useShown';
import { useMeasure } from './useMeasure';
import { GOAL_BOX, usePlacement } from './usePlacement';

const NONE: readonly never[] = [];

/** Whether a wheel over `t` should scroll what it is over: a full card's content that can scroll that way. */
function scrolls(t: Element): boolean {
  for (let el: Element | null = t; el && !el.classList.contains('bc-card'); el = el.parentElement) {
    if (el.scrollHeight > el.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(el).overflowY)) return true;
  }
  return false;
}

/** The toolbar's strip along the top of the viewport and the talk's band along its foot, in bench units. */
function chromeBoxes(cam: Cam, view: View): Box[] {
  const tl = toBench(cam, view, { x: 0, y: 0 });
  const foot = toBench(cam, view, { x: 0, y: view.h - TALK_H });
  return [{ x: tl.x, y: tl.y, w: view.w / cam.z, h: TOOLBAR_H / cam.z }, { x: foot.x, y: foot.y, w: view.w / cam.z, h: TALK_H / cam.z }];
}

function useActions(bench: { current: BenchDetail }): PieceActions {
  return useMemo(() => ({
    moveTo(id, to) {
      const b = bench.current;
      const all = inOrder(b.pieces, null).map((p) => p.id);
      const shown = inOrder(groupDerived(b.pieces).cards, null).map((p) => p.id);
      void apply({ type: 'move', piece_id: id, placement: { order: fullIndex(all, shown, id, to) } });
    },
    remove: (piece) => void apply({ type: 'remove', piece_id: piece.id }),
    archive: (piece) => void apply({ type: 'archive', piece_id: piece.id }),
    grab: () => undefined,
  }), []);
}

interface Props {
  bench: BenchDetail;
  rules: WorkshopKinds | null;
  adding: boolean;
  doneAdding: () => void;
  /** Filled with the way from a screen point to a bench point, for a drop onto the canvas to be pinned where it landed. */
  locate: { current: Locate | null };
  /** Whether the bench's interruption slot holds a card: the camera keeps its rect clear. */
  interrupt: boolean;
}

export function BenchCanvas({ bench, rules, adding, doneAdding, locate, interrupt }: Props) {
  const vp = useRef<HTMLDivElement>(null);
  const world = useRef<HTMLDivElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const latest = useRef(bench);
  latest.current = bench;
  const id = bench.bench.id;
  const closed = bench.bench.closed_at !== null;
  const kinds = useMemo(() => new Map(rules?.kinds.map((k) => [k.name, k]) ?? []), [rules]);
  const measured = useMeasure(world);
  const place = usePlacement(bench, kinds, measured);
  const camera = useCamera(vp, layer, minZoom([...place.boxes.values()]), scrolls);
  const { cam, view } = camera;
  const still = camera.still || dragging.value;
  const inset = insetFor(interrupt, view);
  locate.current = (at) => {
    const r = vp.current?.getBoundingClientRect();
    return r ? under(cam, view, { x: r.left, y: r.top }, at) : null;
  };
  const ids = new Set(place.boxes.keys());
  const herLast = talkPieceLines.value.reduce<HerLine | null>((a, l) => (!a || l.at > a.at || (l.at === a.at && l.turn > a.turn) ? l : a), null);
  const kept = keptInView(place.links, herLast?.pieces ?? [], ids);
  const { focus, setFocus, landing } = useFocus(place, camera, kept, inset);
  const held = useShown(id, place, camera, focus);
  const superseded = supersededBy(place.links, ids);
  const forms = formsOf({ ids: [...ids], focus, links: place.links, pinned: new Set([...place.pinned, ...held.full]), superseded, away: held.away, kept, z: cam.z });
  const rects = new Map([...place.boxes].map(([p, b]) => [p, drawnRect(b, forms.get(p)!, cam.z)]));
  const lines = useHerLines(id, place.cardOf, ids);
  const asides = placeAsides([...lines.byPiece].filter(([p]) => rects.has(p)).map(([p, ls]) => ({
    id: p, anchor: rects.get(p)!, says: lines.fresh(p) ? ls[0]!.text : null, badge: badgeText(ls.length),
  })), place.boxes, [GOAL_BOX, ...chromeBoxes(cam, view)], lift(cam.z), visibleBox(cam, view, inset));
  useSlotGlide(camera, focus === null ? null : rects.get(focus) ?? null, interrupt);
  const act = useActions(latest);
  const order = inOrder(place.cards, null);
  const seen = (p: number) => !!rects.get(p) && onScreen(cam, view, rects.get(p)!);
  useEffect(() => markStamps(stamps.value, new Set(bench.pieces.map((p) => p.id)), seen), [stamps.value]);
  useEffect(() => { if (away.value && seen(away.value.piece)) away.value = null; }, [cam]);
  useLayoutEffect(() => redock(false), [herAt.value, cam]);
  const orphans = draftsOn(id).filter(([p]) => !bench.pieces.some((x) => x.id === p));
  const whole = () => camera.fly(framing([GOAL_BOX, ...place.boxes.values()], view, 0, openingZoom(view), inset));
  return (
    <div class="bcanvas">
      <div class={`bc-view${dragging.value ? ' dragging' : ''}`} ref={vp}
        onPointerDown={(e) => !(e.target as Element).closest('.bc-card, .bc-ui') && camera.pan(e)}>
        <div ref={layer} class={`bc-pan${still ? ' still' : ''}`} style={{ transform: panTransform(cam, view) }}>
        <div ref={world} class={`bc-world${still ? ' still' : ''}${ids.size || !place.cards.length ? '' : ' unready'}`}
          style={{ transform: zoomTransform(cam) }}>
          <Links links={place.links} rects={rects} goal={GOAL_BOX} roots={rootsOf(ids, place.links)} landing={landing} z={cam.z}
            full={new Set([...forms].filter(([, f]) => f === 'card').map(([p]) => p))} />
          <Goal title={bench.bench.title} count={place.cards.length} z={cam.z} />
          {order.map((p, i) => (
            <CanvasCard key={p.id} bench={id} piece={p} kind={kinds.get(p.kind)} derived={place.derived.get(p.id) ?? NONE} rules={rules}
              closed={closed} act={act} index={i} count={order.length} box={place.boxes.get(p.id)} width={cardWidth(kinds.get(p.kind))}
              boxed={!!placeOf(p, pending.value.get(p.id)).box} form={forms.get(p.id) ?? 'card'} z={cam.z} focused={p.id === focus} pinned={place.pinned.has(p.id)}
              landing={landing.has(p.id)} lines={lines.byPiece.get(p.id)} aside={asides.get(p.id)} focus={setFocus} />
          ))}
        </div>
        </div>
      </div>
      <div class="bc-ui bc-side">
        <Legend />
        {orphans.map(([p, d]) => <Orphan key={`o${p}`} bench={id} piece={p} draft={d} />)}
        {adding && rules && <AddPiece bench={id} rules={rules} done={doneAdding} />}
      </div>
      <Toolbar step={camera.step} whole={whole} />
      {!place.cards.length && !adding && !orphans.length && (
        <p class="bc-empty meta">{closed ? 'Nothing was left on this bench.' : bench.shelf.length ? 'Nothing out on this bench.' : 'Nothing on this bench yet. Add a piece or drop a file to start.'}</p>
      )}
    </div>
  );
}
