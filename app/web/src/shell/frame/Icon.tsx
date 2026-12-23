// The sidebar's small line icons, drawn from the design's set: one path each, stroked in the text colour.
const PATHS = {
  home: 'M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z',
  find: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zm9 16-4-4',
  board: 'M4 5h16v14H4zM4 10h16M10 10v9',
  house: 'M3 11 12 3l9 8M5 9v11h14V9M10 20v-6h4v6',
  folder: 'M3 7a1 1 0 0 1 1-1h5l2 2h8a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z',
  screen: 'M3 5h18v11H3zM8 20h8M12 16v4',
  chat: 'M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-8l-4 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z',
  menu: 'M4 7h16M4 12h16M4 17h16',
  plus: 'M12 5v14M5 12h14',
  settings: 'M4 7h9m4 0h3M4 17h3m4 0h9M15 4v6M9 14v6',
  saved: 'M6 3h12v18l-6-4-6 4z',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2',
  check: 'M4 12l5 5L20 6',
  bell: 'M4 17h16l-2-4V9A6 6 0 0 0 6 9v4zM10 20q2 3 4 0',
  person: 'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0',
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return <Stroke d={PATHS[name]} />;
}

/** One path in the house's line style, sized by its place's CSS (20px without any). */
export function Stroke({ d }: { d: string }) {
  return (
    <svg class="ico" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}
