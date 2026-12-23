// The drop and paste handling of a page with files to take: classifies what arrived (`drops.ts`) and sends it where it
// goes. Beside a message box files wait in its tray (`tray.ts`) until Send hands them over (`useHandOver`).
import { useState } from 'preact/hooks';
import { useLocation } from 'preact-iso';
import { chatPath } from '../../chat/chats';
import { dropInChat, dropInNewChat } from '../../chat/drop';
import { pastedOn } from '../attached';
import { addedTo } from '../tray';
import { classifyDrop, textOf } from './drops';

type Send = (text: string, pasted: string | null) => Promise<string | null>;

const carriesFiles = (e: DragEvent) => e.dataTransfer?.types.includes('Files') ?? false;
const carriesText = (e: DragEvent) => e.dataTransfer?.types.some((t) => t === 'text/plain' || t === 'text/uri-list') ?? false;

/** Sends `thread`'s tray from its message box: into the chat whose thread it is, else into one new chat, then opened. */
export function useHandOver(thread: string): (files: readonly File[]) => Promise<void> {
  const { route } = useLocation();
  return async (files) => {
    if (thread.startsWith('chat:')) return dropInChat(files);
    const chat = await dropInNewChat(thread, files);
    if (chat !== null) route(chatPath(chat));
  };
}

/** Handlers for a page's root, and `files` to call with chosen files, for `thread` and its `send`: they join the thread's
 * tray. With no `send` the page takes only files, and they go at once: to `take`, else to one new chat, which is in
 * `project` when one is given. A drop or paste an inner root took is left to it. */
export function useDrops(thread: string, send: Send | null, take?: (files: readonly File[]) => Promise<void>, project: number | null = null) {
  const { route } = useLocation();
  const [over, setOver] = useState(0);
  const files = async (got: readonly File[]) => {
    if (send !== null) return addedTo(thread, got);
    if (take) return take(got);
    const chat = await dropInNewChat(thread, got, project);
    if (chat !== null) route(chatPath(chat));
  };
  const arrive = (text: string, got: readonly File[]) => {
    const kind = classifyDrop(text, got.length);
    if (kind === 'files') void files(got);
    else if (kind === 'chip') pastedOn(thread, text);
    else if (kind === 'line') void send?.(text.trim(), null);
  };
  const taking = (e: DragEvent) => carriesFiles(e) || (send !== null && carriesText(e));
  return {
    over: over > 0,
    files,
    handlers: {
      onDragEnter: (e: DragEvent) => taking(e) && (e.preventDefault(), setOver((n) => n + 1)),
      onDragOver: (e: DragEvent) => taking(e) && e.preventDefault(),
      onDragLeave: (e: DragEvent) => taking(e) && setOver((n) => Math.max(0, n - 1)),
      onDrop: (e: DragEvent) => {
        if (!taking(e) || !e.dataTransfer) return;
        setOver(0);
        if (e.defaultPrevented) return;
        e.preventDefault();
        arrive(textOf(e.dataTransfer), Array.from(e.dataTransfer.files));
      },
      onPaste: (e: ClipboardEvent) => {
        const got = Array.from(e.clipboardData?.files ?? []);
        if (got.length === 0 || e.defaultPrevented) return;
        e.preventDefault();
        arrive('', got);
      },
    },
  };
}
