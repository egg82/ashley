// What a chat's row on a project's page says: its last line as plain text, and how many results it made with when it last
// moved.
import type { ChatSummary } from '../../api/types';
import { lineBlocks, type Block, type Inline } from '../her/markdown.ts';
import { when } from '../her/where.ts';

function words(nodes: readonly Inline[]): string {
  return nodes.map((n) => (n.kind === 'br' ? ' ' : 'value' in n ? n.value : words(n.children))).join('');
}

function blockWords(b: Block): string {
  switch (b.kind) {
    case 'p': return words(b.children);
    case 'code': return b.value;
    case 'list': return b.items.map(words).join(' ');
    case 'table': return [b.head, ...b.rows].flat().map(words).join(' ');
    case 'quote': return b.blocks.map(blockWords).join(' ');
  }
}

/** The chat's last line on one line, hers without its Markdown, the person's own after "You: "; null with no line. */
export function lastLine({ last_line: line }: ChatSummary): string | null {
  if (!line) return null;
  const text = lineBlocks(line.said_by === 'ashley', line.text).map(blockWords).join(' ').replace(/\s+/g, ' ').trim();
  return line.said_by === 'person' ? `You: ${text}` : text;
}

/** "5 results · Yesterday 10:30 am"; the time alone when the chat made nothing or its results were not counted. */
export function rowMeta({ results, last_active_at }: ChatSummary, now = new Date()): string {
  const time = when(last_active_at, now);
  return results ? `${results} ${results === 1 ? 'result' : 'results'} · ${time}` : time;
}
