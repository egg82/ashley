// A result's text edited in place as a new version: its title and body in two boxes, saved as a piece of its own made from
// this one (which stays as it was), drawn under the person's newest turn. An automation's body is its config's JSON as
// stored. Esc or Cancel leaves it as it was.
import { useEffect, useRef, useState } from 'preact/hooks';
import type { BenchPiece, PieceKind } from '../../api/types';
import { rules } from '../workshop/model/benches';
import { editing } from './editing';
import { refresh } from './openChat';
import { saveVersion } from './versionSave';
import { ownTurn, showPiece } from './versions';

export function VersionEdit({ bench, piece, kind }: { bench: number; piece: BenchPiece; kind: PieceKind | undefined }) {
  const [title, setTitle] = useState(piece.title);
  const [body, setBody] = useState(piece.body);
  const [saving, setSaving] = useState(false);
  const [said, setSaid] = useState<string | null>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const automation = kind?.format === 'automation';
  useEffect(() => area.current?.focus({ preventScroll: true }), []);
  const save = async () => {
    if (saving || !title.trim()) return;
    setSaving(true);
    setSaid(null);
    const got = await saveVersion(bench, piece.id, { title: title.trim(), body }, ownTurn());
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
      <p class="pedit-says">{automation
        ? 'Saves as a new version. This one, and anything installed from it, stays as it is. To install the new one, ask Ashley to propose it.'
        : 'Saves as a new version. This one stays as it is.'}</p>
      <div class="pedit-fields">
        <input class="pedit-title" value={title} maxLength={rules.value?.title_max_chars ?? 120} aria-label="Title" onInput={(e) => setTitle(e.currentTarget.value)} />
        <textarea ref={area} class={automation ? 'pedit-body chat-vedit-code' : 'pedit-body'} spellcheck={!automation} value={body} maxLength={kind?.max_chars} aria-label="Text" onInput={(e) => setBody(e.currentTarget.value)} />
      </div>
      {said && <p class="pedit-err" role="alert">{said}</p>}
      <div class="pedit-acts">
        <button class="btn sm primary" type="button" disabled={saving || !title.trim()} onClick={() => void save()}>Save as a new version</button>
        <button class="btn sm ghost" type="button" disabled={saving} onClick={() => { editing.value = null; }}>Cancel</button>
      </div>
    </div>
  );
}
