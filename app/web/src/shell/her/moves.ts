// She moved the person's page (the live feed's `page` event): this page flies there with the shell's own flight, or,
// while the person is in the middle of something (`follow.ts`), her mark shows its away state and the
// page offers to follow. The one owner of `elsewhere`; each open tab decides by its own state.
import { signal } from '@preact/signals';
import { editing } from '../../rooms/chat/editing';
import { bench as chatBench, summary as chatSummary } from '../../rooms/chat/openChat';
import { chatBenchOf, chatOf, pathTo, projectOf, type NavRoomId } from '../rooms';
import { getBenches } from '../../api/benches';
import { follow, replaces, workingAway, type ChangedBy, type PageState } from './follow';

export interface Elsewhere {
  room: NavRoomId;
  path: string;
  /** She moved the page and it stayed (`moved`), or she is working at a bench the page is not on (`working`). */
  kind: 'moved' | 'working';
  /** The bench's title, once known, for `working`. */
  title: string | null;
}

/** Where she went, or is working, while this page stayed, until the person follows, stays or goes somewhere themselves
 * (`pageMoved`). A newer change replaces it (`replaces`). */
export const elsewhere = signal<Elsewhere | null>(null);

function here(): string {
  return location.pathname.replace(/\/+$/, '') || '/';
}

function textOf(el: Element | null): string | null {
  if (el instanceof HTMLTextAreaElement) return el.value;
  if (el instanceof HTMLInputElement) return ['text', 'search', 'url', 'email'].includes(el.type) ? el.value : null;
  if (el instanceof HTMLElement && el.isContentEditable) return el.textContent;
  return null;
}

/** The unlisted bench of the chat the page shows, or of its bench view; null elsewhere and until it is read. */
function ownBench(): number | null {
  const chat = chatOf(here()) ?? chatBenchOf(here());
  const shown = chatBench.value?.bench;
  if (chat === null || chatSummary.value?.id !== chat || !shown || shown.bench_listed) return null;
  return shown.id === chatSummary.value.bench_id ? shown.id : null;
}

function pageNow(): PageState {
  return {
    focusedText: textOf(document.activeElement),
    editing: editing.value !== null,
    ownBench: ownBench(),
  };
}

/** Takes this page to `path`, as the router's own back and forward do. */
export function go(path: string): void {
  history.pushState(null, '', path);
  // The router reads the address on popstate, as it does for back and forward, and the shell flies there.
  dispatchEvent(new PopStateEvent('popstate'));
}

/** The live feed says she moved this person's page to `room` (a bench's project when `bench` is set). */
export function herMoved(room: NavRoomId, bench: number | null): void {
  const path = pathTo(room, bench);
  const now = follow(here(), path, pageNow());
  if (now === 'wait') elsewhere.value = { room, path, kind: 'moved', title: null };
  else if (replaces(elsewhere.value?.kind ?? null, 'moved')) elsewhere.value = null;
  if (now === 'go') go(path);
}

/** The live feed says command `by` changed bench `bench`: when the page is not on it and she made it, her mark shows she
 * is working there, named by the bench's title. The page itself stays where it is. */
export function benchChangedBy(bench: number, by: ChangedBy): void {
  if (!workingAway(projectOf(here()) ?? ownBench(), bench, by) || !replaces(elsewhere.value?.kind ?? null, 'working')) return;
  const offer: Elsewhere = { room: 'workshop', path: pathTo('workshop', bench), kind: 'working', title: null };
  elsewhere.value = offer;
  void getBenches().then((open) => {
    const title = open.benches.find((b) => b.id === bench)?.title;
    if (title && elsewhere.value === offer) elsewhere.value = { ...offer, title };
  }, () => undefined);
}

/** The person taps to follow her. */
export function followHer(): void {
  const to = elsewhere.value;
  elsewhere.value = null;
  if (to) go(to.path);
}

/** The person stays where they are; her mark comes back. */
export function stayHere(): void {
  elsewhere.value = null;
}

/** The page's path changed: wherever the person went, they are no longer waiting to follow her. */
export function pageMoved(): void {
  elsewhere.value = null;
}
