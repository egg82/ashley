// What her tools brought up on a line of hers, each drawn through the parts registry under her words from the sources of
// the screen drawing it. Once the talk has moved on (a later line exists), or a card has been up `foldAfterS` seconds
// where that is set, each folds to a chip that opens on a tap; which are open is this page's alone.
import { useEffect, useState } from 'preact/hooks';
import type { BroughtUp } from '../../api/types';
import { besideParts, chipOf, drawPart, type PartSources } from '../../components/parts/registry';

/** Runs `then` once `on` has held for `afterS` seconds; never without `afterS`. */
function useAfter(on: boolean, afterS: number | undefined, then: () => void) {
  useEffect(() => {
    if (!on || afterS === undefined) return undefined;
    const timer = setTimeout(then, afterS * 1000);
    return () => clearTimeout(timer);
  }, [on, afterS]);
}

function Folded({ item, sources, foldAfterS }: { item: BroughtUp; sources: PartSources; foldAfterS?: number }) {
  const [open, setOpen] = useState(false);
  useAfter(open, foldAfterS, () => setOpen(false));
  return (
    <div class="brought-item">
      <button type="button" class="brought-chip" aria-expanded={open} onClick={() => setOpen(!open)}>
        {chipOf(item.kind, sources, item.ref)}
      </button>
      {open && <div class="brought-card">{drawPart(item.kind, sources, item.ref, item.title)}</div>}
    </div>
  );
}

interface Props {
  items: readonly BroughtUp[];
  sources: PartSources;
  folded: boolean;
  foldAfterS?: number;
}

function cards({ items, sources, folded, foldAfterS }: Props) {
  const known = besideParts(items, sources);
  if (known.length === 0) return null;
  return (
    <div class={`brought${folded ? ' folded' : ''}`}>
      {known.map((item) => folded
        ? <Folded key={`${item.kind}:${item.ref}`} item={item} sources={sources} foldAfterS={foldAfterS} />
        : <div key={`${item.kind}:${item.ref}`} class="brought-card">{drawPart(item.kind, sources, item.ref, item.title)}</div>)}
    </div>
  );
}

function Aging(props: Props) {
  const [stale, setStale] = useState(false);
  useAfter(!props.folded, props.foldAfterS, () => setStale(true));
  return cards({ ...props, folded: props.folded || stale });
}

export function Brought(props: Props) {
  return props.foldAfterS === undefined ? cards(props) : <Aging {...props} />;
}
