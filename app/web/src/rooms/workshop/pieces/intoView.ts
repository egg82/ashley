// Bringing a highlight into view inside its own scroll box, never by scrolling the page.
import { reduced } from '../../../shell/motion';

/** Centres `mark` in `box`; one taller than the box starts at its top. */
export function bringIntoView(box: HTMLElement, mark: HTMLElement): void {
  const top = mark.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop;
  box.scrollTo({ top: Math.max(0, top - Math.max(0, box.clientHeight - mark.offsetHeight) / 2), behavior: reduced() ? 'auto' : 'smooth' });
}
