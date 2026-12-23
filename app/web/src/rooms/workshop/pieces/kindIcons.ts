// The one map from a kind to its icon, one path each in the sidebar icons' stroke (`shell/frame/Icon.tsx`). A kind is
// found by its name, then by its format, so a new kind of a known format has an icon before it is listed here.
import type { PieceKind } from '../../../api/types';

const PATHS: Record<string, string> = {
  document: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
  note: 'M4 4h16v10l-6 6H4zM20 14h-6v6M8 9h8',
  code: 'M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14',
  model: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9',
  circuit: 'M8 8h8v8H8zM10 4v4M14 4v4M10 16v4M14 16v4M4 10h4M4 14h4M16 10h4M16 14h4',
  automation: 'M13 3 5 14h6l-1 7 9-12h-6z',
  wake: 'M12 13h.01M8.5 16.5a5 5 0 1 1 7 0M5.6 19.4a9 9 0 1 1 12.8 0',
  diagram: 'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
  facts: 'M3 8h18v8H3zM7 8v4M11 8v3M15 8v4M19 8v3',
  site: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M3 12h18M12 3q-8 9 0 18M12 3q8 9 0 18',
  video: 'M3 5h18v14H3zM10 9v6l5-3z',
  session: 'M3 4h18v16H3zM7 9l3 3-3 3M13 15h4',
  camera: 'M3 7h13v11H3zM16 11l5-3v9l-5-3z',
  print: 'M7 8V3h10v5M7 17H4v-9h16v9h-3M7 14h10v7H7z',
  reader: 'M12 6v14M12 6q-4-3-9-2v14q5-1 9 2 4-3 9-2V4q-5-1-9 2',
  recipe: 'M4 11h16v5a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4zM2 11h20M9 7q-2-2 0-4M15 7q-2-2 0-4',
  image: 'M3 5h18v14H3zM3 16l5-5 5 5 3-3 5 5M16 9h.01',
  file: 'M20 11l-8 8a5 5 0 0 1-7-7l9-9a3.3 3.3 0 0 1 5 5l-9 9a1.6 1.6 0 0 1-2.5-2.5l8-8',
  clip: 'M3 7h12v10H3zM15 11l6-4v10l-6-4',
  audio: 'M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4',
  job: 'M9 4h6v3H9zM9 5H5v16h14V5h-4M9 14l2 2 4-4',
  chart: 'M4 4v16h16M8 16v-4M12 16V8M16 16v-6',
  interactive: 'M4 7h9M17 7h3M15 5v4M4 17h3M11 17h9M9 15v4',
  capture: 'M3 17h4V7h4v10h2V7h1v10h7',
  checklist: 'M3 6l2 2 3-4M3 16l2 2 3-4M12 7h9M12 17h9',
};

const NEUTRAL = 'M5 5h14v14H5zM12 12h.01';

/** The path of `kind`'s icon: a plain tile for a kind that is not listed or that the rules no longer name. */
export function iconOf(kind: Pick<PieceKind, 'name' | 'format'> | undefined): string {
  return (kind && (PATHS[kind.name] ?? PATHS[kind.format])) || NEUTRAL;
}
