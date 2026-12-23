// A kept text file or PDF opened in place. Text is drawn as Markdown, a table, coloured code or plain text, never as
// HTML; a PDF is handed to the browser's viewer from a blob typed as PDF, since the file's own link is an attachment
// under a sandboxing CSP and a sandboxed frame loads no viewer.
import { useContext, useEffect, useRef, useState } from 'preact/hooks';
import type { BenchPiece } from '../../../api/types';
import { CodeBlock } from '../../../highlight/CodeBlock';
import { MarkdownText } from '../../her/Markdown';
import { bytesText } from '../model/size';
import { tracked } from '../solid/drawing';
import { AsSheet } from '../solid/sheet';
import { Clamp } from './Clamp';
import { Status } from './Status';
import { csvTable, PDF_CAP, readFront, readText, TEXT_CAP, type Shown } from './textFile';
import { useSeen } from './useSeen';

type Kept = NonNullable<BenchPiece['file']>;
type Read = { text: string; cut: boolean };

function Unread() {
  return <div class="pbody"><Status tone="wait" word="Can't be read right now" /></div>;
}

/** The first rows of a table, and a line saying what was left out. */
function Rows({ read }: { read: Read }) {
  const table = csvTable(read.text, read.cut);
  return (
    <>
      <div class="md-scroll">
        <table class="md-table">
          <thead><tr>{table.head.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
          <tbody>{table.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
        </table>
      </div>
      {(table.moreRows || table.moreColumns) && (
        <p class="meta pfile-cut">
          {[table.moreRows && `First ${table.rows.length} rows`, table.moreColumns && `first ${table.head.length} columns`].filter(Boolean).join(', ')} shown
        </p>
      )}
    </>
  );
}

function Words({ shown, read, size }: { shown: Exclude<Shown, { as: 'pdf' }>; read: Read; size: number }) {
  if (!read.text) return <div class="pbody"><span class="meta">The file is empty.</span></div>;
  const cut = read.cut && shown.as !== 'table' && <p class="meta pfile-cut">First {bytesText(TEXT_CAP)} of {bytesText(size)} shown</p>;
  return (
    <>
      <Clamp text={read.text}>
        {shown.as === 'markdown' && <div class="pbody md"><MarkdownText text={read.text} /></div>}
        {shown.as === 'table' && <div class="pbody"><Rows read={read} /></div>}
        {shown.as === 'code' && <div class="pbody code"><CodeBlock code={read.text} language={shown.language} /></div>}
        {shown.as === 'text' && <div class="pbody plain"><p>{read.text}</p></div>}
      </Clamp>
      {cut && <div class="pbody">{cut}</div>}
    </>
  );
}

function Text({ shown, url, size }: { shown: Exclude<Shown, { as: 'pdf' }>; url: string; size: number }) {
  const [read, setRead] = useState<Read | 'failed' | null>(null);
  // The link is renewed each time the bench is read; the bytes are read once.
  useEffect(() => {
    let live = true;
    tracked(readText(url)).then(
      (got) => { if (live) setRead(got); },
      (e: unknown) => {
        console.warn('file read failed', e instanceof Error ? e.message : e);
        if (live) setRead('failed');
      },
    );
    return () => { live = false; };
  }, []);
  if (read === 'failed') return <Unread />;
  if (!read) return <div class="pbody"><span class="meta">Reading…</span></div>;
  return <Words shown={shown} read={read} size={size} />;
}

function Pdf({ file, url }: { file: Kept; url: string }) {
  const box = useRef<HTMLDivElement>(null);
  const { seen } = useSeen(box);
  const [src, setSrc] = useState<string | 'failed' | null>(null);
  useEffect(() => {
    if (!seen) return;
    let live = true;
    let made: string | null = null;
    readFront(url, PDF_CAP).then(
      ({ bytes }) => {
        if (!live) return;
        made = URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }));
        setSrc(made);
      },
      (e: unknown) => {
        console.warn('pdf read failed', e instanceof Error ? e.message : e);
        if (live) setSrc('failed');
      },
    );
    return () => {
      live = false;
      if (made) URL.revokeObjectURL(made);
    };
  }, [seen]);
  if (src === 'failed') return <Unread />;
  return <div ref={box}>{src ? <iframe class="frame-box pdf" src={`${src}#navpanes=0&view=FitH`} title={file.name} /> : <div class="pbody"><span class="meta">Reading…</span></div>}</div>;
}

/** Why a PDF is left to Download here, or null when it can be shown. */
function pdfUnshown(file: Kept, sheet: boolean): string | null {
  if (sheet) return 'A PDF is not drawn in this picture';
  if (!navigator.pdfViewerEnabled) return 'This browser has no PDF viewer';
  if (file.size_bytes > PDF_CAP) return `Larger than ${bytesText(PDF_CAP)}, too large to open here`;
  return null;
}

export function FilePreview({ shown, file, url }: { shown: Shown; file: Kept; url: string }) {
  const sheet = useContext(AsSheet);
  if (shown.as !== 'pdf') return <Text shown={shown} url={url} size={file.size_bytes} />;
  const why = pdfUnshown(file, sheet);
  return why ? <div class="pbody"><span class="meta">{why}</span></div> : <Pdf file={file} url={url} />;
}
