// The files a person has picked, pasted or dragged in and not sent, by thread, as the chips beside what they typed
// (`TrayChips.tsx`). Send hands them over together (`desk/useDrops.ts`); the drop paths (`rooms/chat/drop.ts`) say how each
// one ended. An image holds an object URL for its thumbnail, revoked when it leaves. This tab only, like `unsent.ts`.
import { signal } from '@preact/signals';

/** A file waiting to be sent: `url` is its thumbnail (images only), `why` why the last send did not keep it. */
export type Held = { key: number; file: File; url: string | null; why: string | null };

type Trays = ReadonlyMap<string, readonly Held[]>;

const trays = signal<Trays>(new Map());
let keys = 0;

/** `all` with `thread`'s tray set to `held`; an empty one leaves nothing kept for it. */
export function withTray(all: Trays, thread: string, held: readonly Held[]): Trays {
  const next = new Map(all);
  if (held.length) next.set(thread, held);
  else next.delete(thread);
  return next;
}

/** `all` with those of `files` that `from` holds moved to the end of `to`'s tray. */
export function withMoved(all: Trays, from: string, to: string, files: readonly File[]): Trays {
  const held = all.get(from) ?? [];
  const moving = held.filter((h) => files.includes(h.file));
  const left = withTray(all, from, held.filter((h) => !files.includes(h.file)));
  return withTray(left, to, [...(left.get(to) ?? []), ...moving]);
}

/** What `thread`'s tray holds, in the order it arrived. */
export function trayOn(thread: string): readonly Held[] {
  return trays.value.get(thread) ?? [];
}

const set = (thread: string, held: readonly Held[]) => { trays.value = withTray(trays.value, thread, held); };

const marked = (thread: string, files: readonly File[], why: string | null) =>
  set(thread, trayOn(thread).map((h) => (files.includes(h.file) ? { ...h, why } : h)));

/** `files` were picked, pasted or dragged in on `thread`: they join its tray. */
export function addedTo(thread: string, files: readonly File[]): void {
  const more = files.map((file) => ({ key: ++keys, file, why: null, url: file.type.startsWith('image/') ? URL.createObjectURL(file) : null }));
  set(thread, [...trayOn(thread), ...more]);
}

/** `file` leaves `thread`'s tray, removed or kept; nothing when the tray does not hold it. */
export function takenOut(thread: string, file: File): void {
  for (const h of trayOn(thread)) if (h.file === file && h.url) URL.revokeObjectURL(h.url);
  set(thread, trayOn(thread).filter((h) => h.file !== file));
}

/** `file`'s picture could not be drawn (a type this browser does not decode): its chip shows its name instead. */
export function undrawn(thread: string, file: File): void {
  for (const h of trayOn(thread)) if (h.file === file && h.url) URL.revokeObjectURL(h.url);
  set(thread, trayOn(thread).map((h) => (h.file === file ? { ...h, url: null } : h)));
}

/** `file` was not kept, for `why`: it stays in `thread`'s tray, saying so; whether that tray holds it. */
export function refusedIn(thread: string, file: File, why: string): boolean {
  marked(thread, [file], why);
  return trayOn(thread).some((h) => h.file === file);
}

/** `files` are being sent again, so what was said of them no longer holds. */
export function retrying(thread: string, files: readonly File[]): void {
  marked(thread, files, null);
}

/** Those of `files` still on `from` belong to `to` now. */
export function movedTo(from: string, to: string, files: readonly File[]): void {
  trays.value = withMoved(trays.value, from, to, files);
}
