// The kiosk's live feed, `GET /api/kiosk/live`, seen as the device (`session/feed.ts` keeps it open): her state in any
// shared turn drives her mark (`liveMark`), a turn stored on the device's thread and "something may have been missed"
// go to the callbacks `startLive` is given, which read the conversation back, a change to a screen goes to `listenScreen`'s,
// and what she announces here plays through `speech/announce.ts`. While it is down, `liveUp` is false and
// the page looks for itself on its slow timers.
import type { TurnFailedWhy } from '../session/live';
import { computed } from '@preact/signals';
import { kioskLiveFeed } from '../api/client';
import { reportKioskVisibility } from '../api/screens';
import type { MarkState } from '../components/AshleyMark';
import { createFeed } from '../session/feed';
import { liveTurns } from '../session/liveTurns';
import { createReporting, screenToken } from '../session/screen';
import { kioskCard } from '../camera/card';
import { announced } from '../speech/announce';

const turns = liveTurns();
let readTurn: () => void = () => undefined;
let readAll: () => void = () => undefined;
let turnFailed: (why: TurnFailedWhy) => void = () => undefined;
let screenChanged: (device: number) => void = () => undefined;

const feed = createFeed(() => kioskLiveFeed(screenToken), {
  heard(event) {
    if (event.type === 'state') turns.hear(event.turn, event.state, event.at_most_s * 1000);
    else if (event.type === 'failed') turnFailed(event.why);
    else if (event.type === 'screen') screenChanged(event.device_id);
    else if (event.type === 'announce') void announced(event.clip);
    else if (event.type === 'feed') void kioskCard.read();
    else readTurn();
  },
  resync() {
    turns.lost();
    void kioskCard.read();
    readAll();
  },
  lost: turns.lost,
});

const reporting = createReporting(feed.up, (visible) => reportKioskVisibility(screenToken, visible));

/** Whether the feed is open. */
export const liveUp = feed.up;

/** What the feed says she is doing: speaking over thinking over listening, idle when no turn is going. */
export const liveMark = computed<MarkState>(() => turns.top());

/** Calls `heard` with the device each time a screen of the household changes; the last listener is the one kept. */
export function listenScreen(heard: (device: number) => void): void {
  screenChanged = heard;
}

/** Opens the feed: `onTurn` when a turn is stored on this device's thread, `onFailed` when one there ended with no
 * reply after its request returned pending, `onResync` whenever anything may have been missed. Returns the stop. */
export function startLive(onTurn: () => void, onResync: () => void,
                          onFailed: (why: TurnFailedWhy) => void): () => void {
  readTurn = onTurn;
  turnFailed = onFailed;
  readAll = onResync;
  feed.open();
  reporting.start();
  return () => {
    reporting.stop();
    feed.close();
    turns.lost();
  };
}
