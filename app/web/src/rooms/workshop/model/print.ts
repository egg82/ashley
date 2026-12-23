// A print piece read while it is shown: the page asks where the print stands, and again after the wait each answer gives,
// until an answer says it will not change (`again_ms` 0) or the signal aborts (the card left the screen or the page was
// hidden).
import type { PrintShown } from '../../../api/prints';

/** How long to wait after a request that failed in the page (offline, signed out) before asking again. */
export const FAILED_MS = 20000;

const blank = (state: PrintShown['state'], again_ms: number): PrintShown =>
  ({ state, print_name: null, printer_name: null, printer: null, ended_at: null, again_ms });

/** `read` answering null means there is no such piece, shown as `not_found`. A `read` that throws is shown as
 *  `unreachable`. */
export async function watchPrint(read: (signal: AbortSignal) => Promise<PrintShown | null>, show: (s: PrintShown) => void,
                                 wait: (ms: number, signal: AbortSignal) => Promise<void>, signal: AbortSignal): Promise<void> {
  while (!signal.aborted) {
    let got: PrintShown;
    try {
      got = await read(signal) ?? blank('not_found', 0);
    } catch {
      got = blank('unreachable', FAILED_MS);
    }
    if (signal.aborted) return;
    show(got);
    if (got.again_ms === 0) return;
    await wait(got.again_ms, signal);
  }
}
