// The board page: her board in two columns, with a Full board / Short list switch, a reminder to set from the header, and
// what she may just do (the person's approvals) as a panel over the page that does not hold the page still: Esc closes it.
import { useEffect, useRef, useState } from 'preact/hooks';
import { TrustPanel } from '../../household/TrustPanel';
import { Board } from './Board';
import { NewReminder } from './ReminderForms';

function TrustDialog({ onClose }: { onClose: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    box.current?.focus();
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [onClose]);
  return (
    <dialog open ref={box} class="b-trust" tabIndex={-1} aria-label="What she does without asking">
      <button class="btn sm ghost b-trust-x" type="button" onClick={onClose}>Close</button>
      <TrustPanel />
    </dialog>
  );
}

export function BoardPage() {
  const [short, setShort] = useState(false);
  const [adding, setAdding] = useState(false);
  const [trust, setTrust] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const closeTrust = () => { setTrust(false); opener.current?.focus(); };
  return (
    <div class="page board-page">
      <header class="page-head b-head">
        <h1>Her board</h1>
        <div class="b-tools">
          <button class="btn" type="button" aria-expanded={adding} onClick={() => setAdding(!adding)}>+ Reminder</button>
          <button class="btn" type="button" ref={opener} aria-expanded={trust} onClick={() => (trust ? closeTrust() : setTrust(true))}>What she does without asking</button>
        </div>
      </header>
      {trust && <TrustDialog onClose={closeTrust} />}
      {adding && <NewReminder onDone={() => setAdding(false)} />}
      <div class="b-mode" role="group" aria-label="How much of the board">
        <button class="btn" type="button" aria-pressed={!short} onClick={() => setShort(false)}>Full board</button>
        <button class="btn" type="button" aria-pressed={short} onClick={() => setShort(true)}>Short list</button>
      </div>
      <Board open={null} page={{ short }} />
    </div>
  );
}
