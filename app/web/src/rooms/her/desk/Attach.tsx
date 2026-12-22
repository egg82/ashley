// The attach button (the Pocket's, and Home's Drop a file): opens the phone's file or photo picker (its camera among them, where it offers one), and says
// where a drop got to. A page that passes `from`, its thread, says only how its own drop went.
import { useRef } from 'preact/hooks';
import { chatPath } from '../../chat/chats';
import { dropped } from '../../chat/drop';
import { ACCEPT } from './drops';

export function Attach({ disabled, onFiles, label = 'Attach a photo or file', from }: { disabled: boolean; onFiles: (files: File[]) => void; label?: string; from?: string }) {
  const input = useRef<HTMLInputElement>(null);
  const { working, left, said, from: at } = dropped.value;
  const own = from === undefined || from === at;
  return (
    <div class="pocket-attach">
      <button class="btn" type="button" disabled={disabled || working} onClick={() => input.current?.click()}>
        {working && own ? 'Adding it…' : label}
      </button>
      <input ref={input} class="sr-only" type="file" multiple accept={ACCEPT} tabIndex={-1} aria-label="Photo or file to attach"
        onChange={(e) => {
          const got = Array.from(e.currentTarget.files ?? []);
          e.currentTarget.value = '';
          if (got.length) onFiles(got);
        }} />
      {own && said && <p class="compose-note over" role="status">{said}{left !== null && <> <a href={chatPath(left)}>Open the chat</a></>}</p>}
    </div>
  );
}
