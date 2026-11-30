// The errand card's source on a signed-in person's screens: the card is read by its ref, and read again whenever the
// board's list is (`session/work.ts`), since an errand's checks publish no event of their own. Its actions go through the
// board's own routes and words, and read the list again once they land. Where a tapped answer goes is the shell's (`ask`).
import type { ActDone, ErrandSource } from '../components/parts/sources';
import { refOf } from '../components/parts/errandView';
import { agreeTo } from '../api/agree';
import { undoAction } from '../api/board';
import { ApiError, cancelReminder, confirmAssumed, getErrandCard } from '../api/client';
import { whyNotAgreed } from '../rooms/her/agreeWhy';
import { undoResult, whyNot } from '../rooms/her/board/offers';
import { load as reloadSession } from './session';
import { loadWork, work } from './work';

async function acted(act: () => Promise<string | null>, why: (status?: number, code?: string) => string = whyNot): Promise<ActDone> {
  try {
    const note = await act();
    void loadWork();
    return { note, alert: false };
  } catch (error) {
    const status = error instanceof ApiError ? error.status : undefined;
    if (status === 401) void reloadSession();
    if (status === 404 || status === 409) void loadWork();
    return { note: why(status, error instanceof ApiError ? error.code : undefined), alert: true };
  }
}

export const errandSource: Omit<ErrandSource, 'ask'> = {
  async read(ref) {
    const named = refOf(ref);
    if (!named) return null;
    try {
      return await getErrandCard(named.kind, named.id);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
      if (error instanceof ApiError && error.status === 401) void reloadSession();
      throw error;
    }
  },
  moved: work,
  live(ref) {
    const named = refOf(ref);
    if (named?.kind !== 'open_errand') return null;
    return work.value.find((i) => i.kind === 'open_errand' && i.errand_id === named.id)?.id ?? null;
  },
  undo: (action) => acted(async () => undoResult((await undoAction(action)).how)),
  agree: (proposal) => acted(async () => {
    await agreeTo({ proposal_id: proposal });
    return null;
  }, whyNotAgreed),
  cancel: (check) => acted(async () => {
    await cancelReminder(check);
    return null;
  }),
  confirm: (errand) => acted(async () => {
    await confirmAssumed(errand);
    return null;
  }),
};
