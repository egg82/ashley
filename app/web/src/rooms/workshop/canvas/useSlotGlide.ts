// Runs `slotGlide.ts` when the slot fills or empties. `box` is the focused piece's drawn rect.
import { useEffect, useRef } from 'preact/hooks';
import type { Box } from '../model/mindmap';
import { clearOfSlot, glideBack, type Glide } from './slotGlide';
import type { Camera } from './useCamera';

export function useSlotGlide(camera: Camera, box: Box | null, open: boolean): void {
  const held = useRef<Glide | null>(null);
  useEffect(() => {
    if (open) {
      const to = box ? clearOfSlot(camera.cam, camera.view, box) : null;
      held.current = to ? { from: camera.cam, to } : null;
      if (to) camera.fly(to);
      return;
    }
    const back = glideBack(camera.cam, held.current);
    held.current = null;
    if (back) camera.fly(back);
  }, [open]);
}
