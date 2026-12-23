// The picture above a saved row's title, not interactive: nothing is loaded or drawn until the row is scrolled into view.
// A model is drawn once from its isometric side, kept as a still image and its WebGL context freed; a diagram is its
// drawing made small; anything with words shows the first of them. Whatever cannot be drawn or loaded leaves the kind's icon.
import { useEffect, useRef, useState } from 'preact/hooks';
import type { PieceKind } from '../../api/types';
import { ChartThumb } from '../workshop/pieces/ChartView';
import { ChecklistThumb } from '../workshop/pieces/ChecklistThumb';
import { drawDiagram } from '../workshop/pieces/DiagramView';
import { KindIcon } from '../workshop/pieces/KindIcon';
import { readText, type Shown } from '../workshop/pieces/textFile';
import { useSeen } from '../workshop/pieces/useSeen';
import { VIEWS } from '../workshop/solid/views';
import { tracked } from '../workshop/solid/drawing';
import { filePeek, type Peek } from './peek';
import type { Thumb } from './thumb';

/** The most of a text file a tile reads. */
const PEEK_BYTES = 4 * 1024;

/** The model's isometric view as an image URL; null when the canvas left the screen before it could be drawn. */
async function still(canvas: HTMLCanvasElement, url: string): Promise<string | null> {
  const [stage, res] = await Promise.all([import('../workshop/solid/stage'), fetch(url)]);
  if (!res.ok) throw new Error(`model fetch ${res.status}`);
  const drawn = await stage.drawSheet(canvas, await res.arrayBuffer(), VIEWS[0]!);
  // Read before yielding to the browser, which may clear the drawing buffer once it has composited.
  const image = canvas.clientWidth ? canvas.toDataURL() : null;
  drawn.dispose();
  return image;
}

function Glyph({ kind }: { kind: PieceKind | undefined }) {
  return <span class="saved-glyph"><KindIcon kind={kind} /></span>;
}

function Model({ url, kind }: { url: string; kind: PieceKind | undefined }) {
  const box = useRef<HTMLSpanElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const latest = useRef(url);
  latest.current = url;
  const { seen, again } = useSeen(box);
  const [image, setImage] = useState<string | 'failed' | null>(null);
  useEffect(() => {
    if (!seen || !canvas.current) return;
    let live = true;
    still(canvas.current, latest.current).then(
      (got) => {
        if (!live) return;
        if (got) setImage(got); else again();
      },
      (e: unknown) => {
        console.warn('model thumbnail failed', e instanceof Error ? e.message : e);
        if (live) setImage('failed');
      },
    );
    return () => { live = false; };
  }, [seen]);
  return (
    <span class="saved-thumb" ref={box}>
      {image === 'failed' ? <Glyph kind={kind} /> : image ? <img src={image} alt="" /> : <canvas ref={canvas} />}
    </span>
  );
}

function Diagram({ body, kind }: { body: string; kind: PieceKind | undefined }) {
  const box = useRef<HTMLSpanElement>(null);
  const { seen } = useSeen(box);
  const [svg, setSvg] = useState<string | 'failed' | null>(null);
  useEffect(() => {
    if (!seen) return;
    let live = true;
    drawDiagram(body).then(
      (d) => { if (live) setSvg(d.is === 'svg' ? d.svg : 'failed'); },
      (e: unknown) => {
        console.warn('diagram thumbnail failed', e instanceof Error ? e.message : e);
        if (live) setSvg('failed');
      },
    );
    return () => { live = false; };
  }, [seen, body]);
  if (svg && svg !== 'failed') return <span class="saved-thumb diagram" ref={box} dangerouslySetInnerHTML={{ __html: svg }} />;
  return <span class="saved-thumb" ref={box}>{svg === 'failed' && <Glyph kind={kind} />}</span>;
}

function Words({ peek }: { peek: Peek }) {
  return (
    <span class="saved-thumb" aria-hidden="true">
      {peek.is === 'text' ? (
        <span class={`saved-peek${peek.mono ? ' mono' : ''}`}>{peek.lines.map((l, i) => <span key={i}>{l}</span>)}</span>
      ) : (
        <span class="saved-peek">
          <table>
            {peek.head && <thead><tr>{peek.head.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>}
            <tbody>{peek.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
          </table>
        </span>
      )}
    </span>
  );
}

/** A kept text file's first lines, read once its tile is in view. */
function TextFile({ url, shown, kind }: { url: string; shown: Shown; kind: PieceKind | undefined }) {
  const box = useRef<HTMLSpanElement>(null);
  const latest = useRef(url);
  latest.current = url;
  const { seen } = useSeen(box);
  const [peek, setPeek] = useState<Peek | 'none' | null>(null);
  useEffect(() => {
    if (!seen) return;
    let live = true;
    tracked(readText(latest.current, PEEK_BYTES)).then(
      (got) => { if (live) setPeek(filePeek(shown, got.text, got.cut) ?? 'none'); },
      (e: unknown) => {
        console.warn('file thumbnail failed', e instanceof Error ? e.message : e);
        if (live) setPeek('none');
      },
    );
    return () => { live = false; };
  }, [seen]);
  if (peek && peek !== 'none') return <Words peek={peek} />;
  return <span class="saved-thumb" ref={box}>{peek === 'none' && <Glyph kind={kind} />}</span>;
}

export function SavedThumb({ thumb, kind }: { thumb: Thumb; kind: PieceKind | undefined }) {
  if (thumb.is === 'model') return <Model key={thumb.runId} url={thumb.url} kind={kind} />;
  if (thumb.is === 'diagram') return <Diagram body={thumb.body} kind={kind} />;
  if (thumb.is === 'checklist') return <span class="saved-thumb"><ChecklistThumb body={thumb.body} /></span>;
  if (thumb.is === 'chart') return <span class="saved-thumb"><ChartThumb body={thumb.body} /></span>;
  if (thumb.is === 'image') return <span class="saved-thumb image"><img src={thumb.url} alt="" loading="lazy" decoding="async" /></span>;
  if (thumb.is === 'file') return <TextFile key={thumb.key} url={thumb.url} shown={thumb.shown} kind={kind} />;
  if (thumb.is === 'text' || thumb.is === 'table') return <Words peek={thumb} />;
  return <span class="saved-thumb"><Glyph kind={kind} /></span>;
}
