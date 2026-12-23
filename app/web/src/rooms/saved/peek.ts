// The first of what a result says, for its tile: a few lines, or a table's first rows, read from the piece's own data.
// Null when it says nothing to preview, and the tile is the kind's icon.
import type { BenchPiece, PieceKind } from '../../api/types';
import { parse, type Block, type Inline } from '../her/markdown.ts';
import { parsedConfig, triggerLine } from '../workshop/pieces/automationWords';
import { named, rowsOf } from '../workshop/pieces/factRows';
import { csvTable, type Shown } from '../workshop/pieces/textFile';

export type Peek =
  | { is: 'text'; lines: string[]; mono: boolean }
  | { is: 'table'; head: string[] | null; rows: string[][] };

/** What a tile has room for, and how much of a long body is looked at to find it. */
const LINES = 6;
const ROWS = 4;
const COLUMNS = 3;
export const PEEK_CHARS = 2000;

function lines(all: string[], mono = false): Peek | null {
  const said = all.filter((l) => l.trim()).slice(0, LINES);
  return said.length ? { is: 'text', lines: said, mono } : null;
}

const plain = (nodes: readonly Inline[]): string =>
  nodes.map((n) => (n.kind === 'text' || n.kind === 'code' ? n.value : n.kind === 'br' ? '\n' : plain(n.children))).join('');

/** Markdown's words without its marks. */
function said(block: Block): string[] {
  if (block.kind === 'p') return plain(block.children).split('\n');
  if (block.kind === 'list') return block.items.map((i) => plain(i));
  if (block.kind === 'code') return block.value.split('\n');
  if (block.kind === 'quote') return block.blocks.flatMap(said);
  return [block.head, ...block.rows].map((r) => r.map(plain).join(' · '));
}

const markdown = (text: string): Peek | null => lines(parse(text.slice(0, PEEK_CHARS)).flatMap(said));

/** A kept text file's front, as its tile shows it. */
export function filePeek(shown: Shown, text: string, cut: boolean): Peek | null {
  if (shown.as === 'markdown') return markdown(text);
  if (shown.as !== 'table') return lines(text.slice(0, PEEK_CHARS).split('\n'), shown.as === 'code');
  const table = csvTable(text, cut, ROWS - 1, COLUMNS);
  return table.head.length ? { is: 'table', head: table.head, rows: table.rows } : null;
}

function facts(body: string): Peek | null {
  const rows = rowsOf(body)?.slice(0, ROWS);
  if (!rows?.length) return null;
  return { is: 'table', head: null, rows: rows.map((r) => [named(r), r.unit === undefined ? String(r.value) : `${r.value} ${r.unit}`]) };
}

function wake(body: string): Peek | null {
  const event = parsedConfig(body)?.event;
  return typeof event === 'string' ? lines([`When the house sends ${event.replace(/_/g, ' ')}`]) : null;
}

function site(piece: BenchPiece): Peek | null {
  if (piece.site?.title) return lines([piece.site.title]);
  const url = piece.body.trim();
  return url.startsWith('https://') ? lines([url.slice('https://'.length)]) : null;
}

/** The preview a piece of this kind gives from what it holds; a kept file's comes from its bytes (`filePeek`). */
export function peekOf(piece: BenchPiece, kind: PieceKind): Peek | null {
  switch (kind.format) {
    case 'markdown': return markdown(piece.body);
    case 'plain': return lines(piece.body.slice(0, PEEK_CHARS).split('\n'));
    case 'code': return lines(piece.body.slice(0, PEEK_CHARS).split('\n'), true);
    case 'automation': {
      const trigger = triggerLine(piece.body);
      return trigger ? lines([trigger]) : null;
    }
    case 'wake': return wake(piece.body);
    case 'facts': return facts(piece.body);
    case 'recipe': return piece.recipe ? lines([piece.recipe.name, `${piece.recipe.ingredients.length} ingredients`]) : null;
    case 'reader': return piece.reader?.title ? lines([piece.reader.title]) : null;
    case 'site': return site(piece);
    default: return null;
  }
}
