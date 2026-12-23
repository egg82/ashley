/** The kinds a kiosk's layout may place; a layout naming any other is refused (`kiosk/layout.ts`). */
export const LAYOUT_KINDS = ['clock', 'home', 'conversation', 'controls', 'attention', 'printer', 'agenda', 'weather', 'board', 'todo'] as const;
export type LayoutKind = (typeof LAYOUT_KINDS)[number];
/** The kinds only a signed-in person's screens draw: they read what the kiosk's cookie cannot. */
export const PERSON_KINDS = ['person', 'fact', 'find', 'errand', 'turn', 'bench'] as const;
/** Every kind of part. Each has an entry in the registry (`registry.tsx`); the type fails to compile without one. */
/** The kinds only a reply brings up, never a layout: a page she cited, which reads nothing. */
export const BROUGHT_KINDS = ['web'] as const;
export const PART_KINDS = [...LAYOUT_KINDS, ...PERSON_KINDS, ...BROUGHT_KINDS] as const;
export type PartKind = (typeof PART_KINDS)[number];
