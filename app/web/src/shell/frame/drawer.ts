// The sidebar as a drawer on a narrow screen: open from the top bar or the tab bar, closed by Esc, a tap outside or a page
// pick. Focus goes into it on opening and back to what opened it on closing.
import { useLocation } from 'preact-iso';
import { useCallback, useEffect, useRef, useState } from 'preact/hooks';

export type Drawer = { open: boolean; show: () => void; hide: () => void; toggle: () => void };

export function useDrawer(): Drawer {
  const { path } = useLocation();
  const [open, setOpen] = useState(false);
  const opener = useRef<Element | null>(null);
  const show = useCallback(() => { opener.current = document.activeElement; setOpen(true); }, []);
  const hide = useCallback(() => setOpen(false), []);
  const toggle = useCallback(() => (open ? hide() : show()), [open, show, hide]);
  useEffect(hide, [path, hide]);
  useEffect(() => {
    if (!open) return;
    document.querySelector<HTMLElement>('.sidebar a')?.focus();
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') hide(); };
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('keydown', esc);
      if (opener.current instanceof HTMLElement && opener.current.isConnected) opener.current.focus();
    };
  }, [open, hide]);
  return { open, show, hide, toggle };
}
