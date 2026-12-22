// What the last change to a result did, with its Undo; it goes after a few seconds or when the page is left.
import { useEffect } from 'preact/hooks';
import { dismiss, toast } from './pieceActs';

export function Toast() {
  useEffect(() => dismiss, []);
  const shown = toast.value;
  return (
    <div class="act-toast-at" role="status">
      {shown && (
        <p class="act-toast">
          <span>{shown.text}</span>
          {shown.undo && <button class="btn sm" type="button" onClick={shown.undo}>Undo</button>}
        </p>
      )}
    </div>
  );
}
