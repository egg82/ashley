// What the last change to a fact said, as a toast that clears itself, and the hint `HoldToForget` is described by.
// Mounted once where facts are drawn.
import { useEffect } from 'preact/hooks';
import { note } from './memory';

const NOTE_MS = 4200;

export function FactNote() {
  const n = note.value;
  useEffect(() => {
    if (!n) return;
    const t = setTimeout(() => (note.value = null), NOTE_MS);
    return () => clearTimeout(t);
  }, [n]);
  return (
    <>
      <span id="forget-how" hidden>Hold for about a second. It deletes the fact and its history for good.</span>
      <div class={`toast${n?.forgot ? ' forgot' : ''}`} role="status" hidden={!n}>{n?.text}</div>
    </>
  );
}
