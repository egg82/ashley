// A camera piece read while it is shown: the page asks what the camera shows, and again after the wait each answer
// gives, until the signal aborts (the card left the screen or the page was hidden).
import type { CameraShown } from '../../../api/cameras';

/** How long to wait after a request that failed in the page (offline, signed out) before asking again. */
export const FAILED_MS = 20000;

/** `read` answering null means there is no such piece, which is shown as `gone` and ends the asking. */
export async function watchCamera(read: (signal: AbortSignal) => Promise<CameraShown | null>, show: (s: CameraShown) => void,
                                  wait: (ms: number, signal: AbortSignal) => Promise<void>, signal: AbortSignal): Promise<void> {
  while (!signal.aborted) {
    let got: CameraShown | null;
    try {
      got = await read(signal);
    } catch {
      got = { state: 'unreachable', ice_servers: [], again_ms: FAILED_MS };
    }
    if (signal.aborted) return;
    if (got === null) {
      show({ state: 'gone', ice_servers: [], again_ms: FAILED_MS });
      return;
    }
    show(got);
    await wait(got.again_ms, signal);
  }
}
