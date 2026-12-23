// How a piece's body is shown, chosen by its kind's data (`GET /api/workshop/kinds`), never by its name: a `stored`
// kind's body is its content, shown by the kind's `format` (Markdown, plain text as typed, code in a block with her highlighted lines, `CodeView.tsx`, or an
// automation's summary with its JSON, or a reader's page text with her highlight, `ReaderView.tsx`, or a diagram's Mermaid source drawn, `DiagramView.tsx`, or a chart's numbers drawn, `ChartView.tsx`, or her own page run in a sealed frame, `InteractiveView.tsx`, or the trace in the file a capture names, `CaptureView.tsx`, or a recipe as a card, `RecipeView.tsx`); a `live` kind's body is a reference shown as it is now: in a frame (`FrameView.tsx`), a Claude Code session's screen (`SessionView.tsx`), a household camera (`CameraView.tsx`) or a queued print (`PrintView.tsx`); a `large` kind's body names bytes the server keeps, shown by `FileView.tsx` (an image with her outlined region, `PictureView.tsx`); a
// kind the rules no longer list is shown as plain text, saying so.
import type { BenchPiece, PieceKind } from '../../../api/types';
import { languageNamed } from '../../../highlight/languages';
import { MarkdownText } from '../../her/Markdown';
import { AutomationView } from './AutomationView';
import { CaptureView } from './CaptureView';
import { ChartView } from './ChartView';
import { ChecklistView } from './ChecklistView';
import { isCircuit } from './circuitFacts';
import { CircuitView } from './CircuitView';
import { Clamp } from './Clamp';
import { CodeView } from './CodeView';
import { DiagramView } from './DiagramView';
import { JobView } from './JobView';
import { FactsView } from './FactsView';
import { ModelView } from './ModelView';
import { WakeView } from './WakeView';
import { SiteView, VideoView } from './FrameView';
import { SessionView } from './SessionView';
import { CameraView } from './CameraView';
import { PrintView } from './PrintView';
import { FileView } from './FileView';
import { InteractiveView } from './InteractiveView';
import { MediaView } from './MediaView';
import { ReaderView } from './ReaderView';
import { RecipeView } from './RecipeView';
import { isModel } from './modelFacts';

function Unknown({ piece }: { piece: BenchPiece }) {
  return (
    <Clamp text={piece.body}>
      <div class="pbody plain">
        <span class="unk">a kind this page doesn't know, “{piece.kind}”, shown as plain text</span>
        <p>{piece.body}</p>
      </div>
    </Clamp>
  );
}

function Live({ bench, piece, format }: { bench: number; piece: BenchPiece; format: PieceKind['format'] }) {
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to set it.</span></div>;
  if (format === 'site') return <SiteView piece={piece} />;
  if (format === 'video') return <VideoView bench={bench} piece={piece} />;
  if (format === 'session') return <SessionView body={piece.body} />;
  if (format === 'camera') return <CameraView bench={bench} piece={piece} />;
  if (format === 'print') return <PrintView bench={bench} piece={piece} />;
  return <div class="pbody"><span class="unk">a live source, which this page can't show</span></div>;
}

function Written({ piece, kind }: { piece: BenchPiece; kind: PieceKind }) {
  const { format } = kind;
  if (format === 'plain') return <div class="pbody plain"><p>{piece.body}</p></div>;
  if (format === 'automation') return <AutomationView body={piece.body} title={piece.title} />;
  if (format === 'wake') return <WakeView piece={piece} />;
  if (format === 'facts') return <FactsView body={piece.body} />;
  if (format === 'recipe') return <RecipeView piece={piece} />;
  if (format === 'diagram') return <DiagramView body={piece.body} />;
  return <div class="pbody md"><MarkdownText text={piece.body} /></div>;
}

function Stored({ piece, kind, closed }: { piece: BenchPiece; kind: PieceKind; closed: boolean }) {
  if (isModel(kind)) return <ModelView piece={piece} kind={kind} />;
  if (isCircuit(kind)) return <CircuitView piece={piece} kind={kind} />;
  if (!piece.body.trim()) return <div class="pbody"><span class="meta">Empty. Edit to write in it.</span></div>;
  if (kind.format === 'diagram') return <Written piece={piece} kind={kind} />;
  if (kind.format === 'code') return <CodeView piece={piece} language={languageNamed(kind.language)} closed={closed} />;
  return <Clamp text={piece.body}><Written piece={piece} kind={kind} /></Clamp>;
}

/** `reread` reads the page back after a body changes itself; a `closed` body never does. */
export function PieceBody({ bench, piece, kind, closed = false, reread = async () => {} }: { bench: number; piece: BenchPiece; kind: PieceKind | undefined; closed?: boolean; reread?: () => Promise<void> }) {
  if (!kind) return <Unknown piece={piece} />;
  if (kind.format === 'job') return <JobView bench={bench} body={piece.body} closed={closed} />;
  if (kind.format === 'checklist') return <ChecklistView bench={bench} piece={piece} closed={closed} reread={reread} />;
  if (kind.format === 'reader') return <ReaderView bench={bench} piece={piece} closed={closed} />;
  if (kind.format === 'clip' || kind.format === 'audio') return <MediaView bench={bench} piece={piece} video={kind.format === 'clip'} />;
  if (kind.family === 'large') return <FileView piece={piece} closed={closed} />;
  if (kind.format === 'chart') return <ChartView body={piece.body} />;
  if (kind.format === 'interactive' && piece.body.trim()) return <InteractiveView bench={bench} piece={piece} />;
  if (kind.format === 'capture') return <CaptureView bench={bench} piece={piece} />;
  return kind.family === 'live' ? <Live bench={bench} piece={piece} format={kind.format} /> : <Stored piece={piece} kind={kind} closed={closed} />;
}
