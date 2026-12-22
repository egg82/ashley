// A project's Log: the button on its page and the list it opens (`log.ts`). A row goes to its piece; Undo is the
// bench's own Undo and, for a turn of hers, the chat's "Undo this turn".
import { useLocation } from 'preact-iso';
import { useEffect, useRef, useState } from 'preact/hooks';
import type { BenchDetail } from '../../api/types';
import { act, takeBackTurn, takingBack } from '../chat/pieceActs';
import { Toast } from '../chat/Toast';
import { moment } from '../memory/facts';
import { refresh } from '../workshop/model/bench';
import { logEntries, logFull, type LogEntry, type LogRow } from './log';
import { piecePath } from './piecePath';

const who = (hers: boolean) => (hers ? 'Ashley' : 'You');

function Says({ row }: { row: LogRow }) {
  return (
    <>
      <span class="pj-log-what"><span class={row.hers ? 'her-meta' : undefined}>{who(row.hers)}</span> {row.did}{row.title !== null && <> <b>{row.title}</b></>}</span>
      <small class="meta">{moment(row.at)}{row.undone && ' · Undone'}</small>
    </>
  );
}

function Row({ bench, row, go }: { bench: number; row: LogRow; go: (piece: number) => void }) {
  const piece = row.piece;
  return (
    <li class="pj-chat">
      {piece === null
        ? <span class="pj-chat-text"><Says row={row} /></span>
        : <button class="pj-chat-text pj-log-go" type="button" onClick={() => go(piece)}><Says row={row} /></button>}
      {row.canUndo && <button class="btn sm" type="button" onClick={() => void act(bench, { type: 'undo', seq: row.seq }, 'Undone', refresh)}>Undo</button>}
    </li>
  );
}

function Entry({ bench, entry, go }: { bench: number; entry: LogEntry; go: (piece: number) => void }) {
  const { rows, turnSeq } = entry;
  const first = rows[0]!;
  const alone = rows.length === 1;
  const turnUndo = turnSeq !== null && !(alone && first.canUndo) && (
    <button class="linkish" type="button" disabled={takingBack.value} onClick={() => void takeBackTurn(bench, turnSeq, refresh)}>Undo this turn</button>
  );
  return (
    <li class="pj-log-entry">
      {alone
        ? <ul class="pj-chats"><Row bench={bench} row={first} go={go} /></ul>
        : (
          <details>
            <summary>
              <span class="pj-log-what"><span class="her-meta">Ashley</span> made {rows.length} changes</span>
              <small class="meta">{moment(first.at)}{rows.every((r) => r.undone) && ' · Undone'}</small>
            </summary>
            <ul class="pj-chats">{rows.map((r) => <Row key={r.seq} bench={bench} row={r} go={go} />)}</ul>
          </details>
        )}
      {turnUndo}
    </li>
  );
}

function Dialog({ bench, close }: { bench: BenchDetail; close: () => void }) {
  const { route } = useLocation();
  const dialog = useRef<HTMLDialogElement>(null);
  const shown = useRef(true);
  useEffect(() => {
    const d = dialog.current!;
    d.showModal();
    d.addEventListener('close', close);
    return () => {
      shown.current = false;
      d.removeEventListener('close', close);
      if (d.open) d.close();
    };
  }, []);
  const go = async (piece: number) => {
    const to = await piecePath(bench.bench.id, piece);
    if (!shown.current) return;
    close();
    route(to);
  };
  const entries = logEntries(bench);
  const full = logFull(bench.recent);
  return (
    <dialog class="cn-dialog" ref={dialog} aria-label="Project log" onClick={(e) => e.target === dialog.current && close()}>
      <div class="cn-dhead">
        <h2>Project log</h2>
        <button class="btn sm ghost" type="button" aria-label="Close" onClick={close}>✕</button>
      </div>
      <div class="cn-dbody pj-log">
        {!entries.length && <p class="meta">{full ? 'No changes among the latest commands.' : 'Nothing has changed yet.'}</p>}
        <ul>{entries.map((e) => <Entry key={e.rows[e.rows.length - 1]!.seq} bench={bench.bench.id} entry={e} go={(p) => void go(p)} />)}</ul>
        {full && <p class="meta">Only the latest changes are listed. Older ones aren't shown.</p>}
      </div>
      <Toast />
    </dialog>
  );
}

export function ProjectLog({ bench }: { bench: BenchDetail }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button class="btn pj-log-open" type="button" aria-haspopup="dialog" onClick={() => setOpen(true)}>Log</button>
      {open && <Dialog bench={bench} close={() => setOpen(false)} />}
    </>
  );
}
