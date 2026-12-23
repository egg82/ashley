// A page's title, renamed in place (`titleEdit.ts`): click it, Enter or leaving the box saves, Esc puts it back.
import { useEffect, useRef } from 'preact/hooks';
import type { TitleEdit } from './titleEdit';

export function RenameTitle({ edit, title, kind, label, max }: { edit: TitleEdit; title: string; kind: string; label: string; max: number | undefined }) {
  const box = useRef<HTMLInputElement>(null);
  const editing = edit.editing.value;
  useEffect(() => { if (editing) box.current?.select(); }, [editing]);
  if (!editing) return <h1 class={kind}><button type="button" title="Rename" onClick={edit.start}>{title}</button></h1>;
  const save = () => void edit.commit(box.current?.value ?? '', title);
  return (
    <>
      <input ref={box} class={`${kind} edit`} aria-label={label} defaultValue={title} maxLength={max}
        onKeyDown={(e) => {
          if (e.key === 'Enter') save();
          if (e.key === 'Escape') edit.cancel();
        }}
        onBlur={save} />
      {edit.failed.value && <span class="meta title-failed" role="alert">Couldn't rename it. Try again.</span>}
    </>
  );
}
