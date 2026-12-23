// The pieces a body may name and go to, given by the page that draws it: `find` answers a piece's title, with `go` when
// this page can bring it into view; nothing for a piece the page no longer holds. Null where no page gives one.
import { createContext } from 'preact';
import type { CaptureShown } from '../../../api/captures';

export type Found = { title: string; go?: () => void };

export const Plan = createContext<{ find: (id: number) => Found | undefined } | null>(null);

/** True where the pieces are drawn to be photographed, where nothing of a job's session is read or shown. */
export const Photographed = createContext(false);

/** True for a card that lies under its own large view. */
export const Covered = createContext(false);

/** What each capture piece shows, by its id, where the page was given it and has no session to ask with; null elsewhere. */
export const Captured = createContext<Record<string, CaptureShown> | null>(null);
