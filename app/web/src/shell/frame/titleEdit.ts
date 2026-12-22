// A title renamed in place: whether its box is open and whether the last save failed. Blank or unchanged text closes the
// box without saving; a save that did not take leaves it open. `commit` does nothing once the box is closed or while a
// save is on its way, so the blur that follows Enter or Esc sends nothing.
import { signal } from '@preact/signals';

export type TitleEdit = ReturnType<typeof titleEdit>;

export function titleEdit(save: (title: string) => Promise<boolean>) {
  const editing = signal(false);
  const failed = signal(false);
  let sending = false;
  const close = () => { editing.value = false; };
  return {
    editing,
    failed,
    start() {
      failed.value = false;
      editing.value = true;
    },
    cancel: close,
    async commit(typed: string, current: string): Promise<void> {
      if (!editing.value || sending) return;
      const next = typed.trim();
      if (next === '' || next === current) return close();
      sending = true;
      const took = await save(next);
      sending = false;
      if (took) close();
      else failed.value = true;
    },
  };
}
