// A result's text edited in place as a new version: its title and body in two boxes, saved as a piece of its own made from
// this one (which stays as it was), drawn under the person's newest turn. Esc or Cancel leaves it as it was.
import { signal } from '@preact/signals';
import { useEffect, useRef, useState } from 'preact/hooks';
import type { BenchPiece, NewVersionRequest, PieceKind } from '../../api/types';
import { newVersion } from '../../api/versions';
import { rules } from '../workshop/model/benches';
import { whyNot } from '../workshop/pieces/why';
import { refresh } from './openChat';
import { ownTurn, showPiece } from './versions';

/** The piece being edited as a new version, if one is. */
export const editing = signal<number | null>(null);

const FAILED = "Not saved. It didn't go through; what you typed is still here.";

/** Makes the version: the new piece's id (null when the answer named none), or why it was not made. */
async function attempt(bench: number, piece: number, text: NewVersionRequest): Promise<{ made: number | null } | { why: string }> {
  try {
    const got = await newVersion(bench, piece, text, ownTurn());
    if (got.status === 200 && 'applied' in got) return { made: got.applied.piece_id ?? null };
    return { why: 'refused' in got ? whyNot(got.refused.reason) : FAILED };
  } catch {
    return { why: FAILED };
  }
}

export function VersionEdit({ bench, piece, kind }: { bench: number; piece: BenchPiece; kind: PieceKind | undefined }) {
  const [title, setTitle] = useState(piece.title);
  const [body, setBody] = useState(piece.body);
  const [saving, setSaving] = useState(false);
  const [said, setSaid] = useState<string | null>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  useEffect(() => area.current?.focus({ preventScroll: true }), []);
  const save = async () => {
    if (saving || !title.trim()) return;
    setSaving(true);
    setSaid(null);
    const got = await attempt(bench, piece.id, { title: title.trim(), body });
    setSaving(false);
    if ('why' in got) return setSaid(got.why);
    editing.value = null;
    await refresh();
    requestAnimationFrame(() => got.made !== null && showPiece(got.made));
  };
  return (
    <div class="pedit chat-vedit" onKeyDown={(e) => {
      if (e.key === 'Escape') { e.stopPropagation(); editing.value = null; }
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') void save();
    }}>
      <p class="pedit-says">Saves as a new version. This one stays as it is.</p>
      <div class="pedit-fields">
        <input class="pedit-title" value={title} maxLength={rules.value?.title_max_chars ?? 120} aria-label="Title" onInput={(e) => setTitle(e.currentTarget.value)} />
        <textarea ref={area} class="pedit-body" value={body} maxLength={kind?.max_chars} aria-label="Text" onInput={(e) => setBody(e.currentTarget.value)} />
      </div>
      {said && <p class="pedit-err" role="alert">{said}</p>}
      <div class="pedit-acts">
        <button class="btn sm primary" type="button" disabled={saving || !title.trim()} onClick={() => void save()}>Save as a new version</button>
        <button class="btn sm ghost" type="button" disabled={saving} onClick={() => { editing.value = null; }}>Cancel</button>
      </div>
    </div>
  );
}
