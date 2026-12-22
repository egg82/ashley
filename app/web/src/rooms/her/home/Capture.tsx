// Home's capture row: three quick ways to hand her something. Do this and Remember this start the composer's line and
// put the cursor in it; Drop a file opens the file picker (what a drop or a pick does is `desk/useDrops.ts`).
import { Attach } from '../desk/Attach';
import { typedOn, unsentOn } from '../unsent';

function start(thread: string, words: string): void {
  if (!unsentOn(thread).trim()) typedOn(thread, words);
  const box = document.querySelector<HTMLTextAreaElement>('.home .compose textarea');
  box?.focus();
  box?.setSelectionRange(box.value.length, box.value.length);
}

export function Capture({ thread, disabled, onFiles }: { thread: string; disabled: boolean; onFiles: (files: File[]) => void }) {
  return (
    <div class="home-capture">
      <button class="btn" type="button" disabled={disabled} onClick={() => start(thread, 'Do this: ')}>Do this</button>
      <button class="btn" type="button" disabled={disabled} onClick={() => start(thread, 'Remember this: ')}>Remember this</button>
      <Attach label="Drop a file" disabled={disabled} from={thread} onFiles={onFiles} />
    </div>
  );
}
