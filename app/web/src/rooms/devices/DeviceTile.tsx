// One device on its room's shelf: a flat line glyph of what it is, its name, and its kind and audience in mono.
import type { ListedDevice } from '../../api/types';
import { select, selected } from './devices';
import { type Glyph, glyphOf } from './plan';
import { kindOf, whoMark } from './sentence';

const PATHS: Record<Glyph, preact.JSX.Element> = {
  satellite: <><circle cx="12" cy="13.5" r="7.5" /><circle cx="12" cy="13.5" r="2.4" /><path d="M6.5 4.6a10 10 0 0 1 11 0" /></>,
  screen: <><rect x="3" y="4.5" width="18" height="13" rx="2" /><path d="M9 20.5h6" /></>,
  discord: <><path d="M4 5.5h16v10.5h-9.5l-4 3.2v-3.2H4z" /><path d="M9 10.5h.01M15 10.5h.01" /></>,
  house: <><path d="M3.5 11 12 4.2l8.5 6.8v9.3h-17z" /><path d="M10 20.3v-5.2h4v5.2" /></>,
};

export function GlyphMark({ d, big }: { d: ListedDevice; big?: boolean }) {
  return <svg class={`dg${big ? ' big' : ''}`} viewBox="0 0 24 24" aria-hidden="true">{PATHS[glyphOf(d)]}</svg>;
}

export function DeviceTile({ d }: { d: ListedDevice }) {
  return (
    <button class="dt" type="button" aria-pressed={selected.value === d.id} onClick={() => select(d.id)}>
      <GlyphMark d={d} />
      <span>
        <b>{d.name}</b>
        <span class="meta">{kindOf(d)} · {whoMark(d.audience)}</span>
      </span>
    </button>
  );
}
