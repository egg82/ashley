// Highlighted lines of a code piece: the words that name them, and highlighted HTML with them wrapped in a mark.
import type { BenchPiece } from '../../../api/types';

export type LinesPointer = NonNullable<BenchPiece['line_pointer']>;

/** Lines counted from 1, `first` to `last` both included. */
export type LineRange = Pick<LinesPointer, 'first' | 'last'>;

export function lineWords({ first, last }: LineRange): string {
  return first === last ? `line ${first}` : `lines ${first} to ${last}`;
}

export function escapeHtml(text: string): string {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

/** `html`, highlight.js's or escaped text (spans, newlines and text only), with lines `first` to `last` and their newline
 * inside one `<mark class="code-mark">`. Spans open across an edge of the mark are closed and opened again. */
export function markLines(html: string, { first, last }: LineRange): string {
  const open: string[] = [];
  let out = '';
  let line = 1;
  let marking = false;
  const edge = (tag: string) => { out += '</span>'.repeat(open.length) + tag + open.join(''); };
  for (const token of html.match(/<[^>]*>|\n|[^<\n]+/g) ?? []) {
    if (!marking && line === first) {
      edge('<mark class="code-mark">');
      marking = true;
    }
    out += token;
    if (token === '</span>') open.pop();
    else if (token.startsWith('<')) open.push(token);
    else if (token === '\n') {
      line += 1;
      if (marking && line === last + 1) {
        edge('</mark>');
        marking = false;
      }
    }
  }
  if (marking) edge('</mark>');
  return out;
}
