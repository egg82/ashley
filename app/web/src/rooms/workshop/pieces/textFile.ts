// What a kept file can be shown as in place, and the bounded read behind it. A file's bytes are anybody's: they are
// read up to a cap, shown only as text (or handed to the browser's PDF viewer as a PDF), and said to be cut when they are.
import { languageNamed, type Language } from '../../../highlight/languages.ts';

/** The most of a text file a result reads and draws. */
export const TEXT_CAP = 64 * 1024;
/** The largest PDF fetched to be shown in place; a larger one is downloaded. */
export const PDF_CAP = 20 * 1000 * 1000;
export const TABLE_ROWS = 50;
export const TABLE_COLUMNS = 20;

export type Shown =
  | { as: 'markdown' } | { as: 'table' } | { as: 'code'; language: Language } | { as: 'text' } | { as: 'pdf' };

/** How a file is shown, by the media type the server judged and then its name's extension; null is Download only. */
export function shownAs(mediaType: string, name: string): Shown | null {
  if (mediaType === 'application/pdf') return { as: 'pdf' };
  if (!mediaType.startsWith('text/') && mediaType !== 'application/json') return null;
  const ext = name.includes('.') ? name.split('.').at(-1)!.toLowerCase() : '';
  const language = mediaType === 'application/json' ? 'json' : languageNamed(ext);
  if (mediaType === 'text/markdown' || language === 'markdown') return { as: 'markdown' };
  if (mediaType === 'text/csv' || ext === 'csv') return { as: 'table' };
  return language ? { as: 'code', language } : { as: 'text' };
}

/** At most `cap` bytes from the front of `url`, and whether there was more. Asks for that range, and stops reading
 *  there when the whole file is sent anyway. */
export async function readFront(url: string, cap: number): Promise<{ bytes: Uint8Array<ArrayBuffer>; cut: boolean }> {
  const res = await fetch(url, { headers: { Range: `bytes=0-${cap - 1}` } });
  if (!res.ok || !res.body) throw new Error(`file fetch ${res.status}`);
  const total = Number(res.headers.get('content-range')?.split('/')[1] ?? 0);
  const reader = res.body.getReader();
  const bytes = new Uint8Array(cap);
  let at = 0;
  let cut = total > cap;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const fits = value.subarray(0, cap - at);
    bytes.set(fits, at);
    at += fits.length;
    if (fits.length < value.length) {
      cut = true;
      void reader.cancel();
      break;
    }
  }
  return { bytes: bytes.subarray(0, at), cut };
}

/** The front of a text file; a character split by the cut is left off. */
export async function readText(url: string, cap = TEXT_CAP): Promise<{ text: string; cut: boolean }> {
  const { bytes, cut } = await readFront(url, cap);
  return { text: new TextDecoder().decode(bytes, { stream: cut }), cut };
}

export interface Table { head: string[]; rows: string[][]; moreRows: boolean; moreColumns: boolean }

/** The first rows of CSV text, quoted fields read as written. `cut` says the text stops short of the file, so its
 *  last line is half a row and is left off. */
export function csvTable(text: string, cut: boolean, maxRows = TABLE_ROWS, maxColumns = TABLE_COLUMNS): Table {
  const all: string[][] = [];
  let row: string[] = [];
  let field = '';
  let quoted = false;
  let moreColumns = false;
  const endField = () => {
    if (row.length < maxColumns) row.push(field); else moreColumns = true;
    field = '';
  };
  const endRow = () => {
    endField();
    if (row.length > 1 || row[0] !== '') all.push(row);
    row = [];
  };
  let i = 0;
  // one past the head and the rows shown, to know whether there are more
  for (; i < text.length && all.length < maxRows + 2; i += 1) {
    const c = text[i]!;
    if (quoted) {
      if (c !== '"') field += c;
      else if (text[i + 1] === '"') { field += '"'; i += 1; }
      else quoted = false;
    } else if (c === '"' && field === '') quoted = true;
    else if (c === ',') endField();
    else if (c === '\n') endRow();
    else if (c !== '\r') field += c;
  }
  if (i >= text.length && !cut && (field !== '' || row.length)) endRow();
  const [head = [], ...rows] = all;
  return { head, rows: rows.slice(0, maxRows), moreRows: rows.length > maxRows || cut, moreColumns };
}
