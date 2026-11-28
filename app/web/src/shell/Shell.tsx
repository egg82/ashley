// The app: one field, her at the centre, rooms at bearings. Until a person is signed in and she has answered, the
// camera stays on the sign-in face; after that the path picks the room and a change of path flies there.
import { effect } from '@preact/signals';
import { useLocation } from 'preact-iso';
import { useEffect, useLayoutEffect, useRef } from 'preact/hooks';
import { closeLive, onResync, openLive } from '../session/live';
import { loadHousehold } from '../household/household';
import { load, person, status } from '../session/session';
import { watchBuild } from '../session/watch';
import { watchWork } from '../session/work';
import { loadingLines } from '../signin/LoadingLines';
import { reveal, revealed, unreveal } from '../signin/reveal';
import { World } from './field/World';
import { flying, flyTo, land } from './flight';
import { FollowHer } from './her/FollowHer';
import { pageMoved } from './her/moves';
import { TravellingMark } from './her/TravellingMark';
import { roomForPath, type RoomId } from './rooms';
import { CameraFeed } from '../camera/CameraFeed';
import { screenCard } from '../camera/card';
import { Announcement } from '../speech/Announcement';
import { scrollToAnchor } from './anchor';
import { Stage } from './Stage';
import { PocketBar } from './topbar/PocketBar';
import { Topbar } from './topbar/Topbar';

effect(() => {
  document.documentElement.toggleAttribute('data-flying', flying.value);
});

effect(() => {
  if (status.value !== 'signed-in') return;
  const watcher = watchBuild();
  const unsubscribe = onResync(watcher.check);
  return () => {
    unsubscribe();
    watcher.stop();
  };
});

effect(() => {
  if (status.value !== 'signed-in') return;
  return watchWork();
});

effect(() => {
  if (status.value === 'signed-in') void loadHousehold();
});

effect(() => {
  if (status.value === 'signed-in') openLive();
  else closeLive();
});

effect(() => {
  if (status.value === 'signed-in' && !revealed.peek()) void reveal(loadingLines().length);
  else if (status.value !== 'signed-in') unreveal();
});

/** Sends the camera to `target`: lands on the first one, flies to every one after. */
function useCamera(target: RoomId): void {
  const landed = useRef(false);
  useLayoutEffect(() => {
    document.documentElement.dataset.room = target;
    if (landed.current) flyTo(target);
    else land(target);
    landed.current = true;
  }, [target]);
}

export function Shell() {
  const { path, url } = useLocation();
  useEffect(() => void load(), []);
  useEffect(pageMoved, [path]);
  const who = person.value;
  const target: RoomId = status.value === 'signed-in' && revealed.value && who ? roomForPath(path).id : 'signin';
  useCamera(target);
  useEffect(scrollToAnchor, [url, target]);
  return (
    <>
      <World />
      {who && target !== 'signin' && <Topbar person={who} />}
      <Stage />
      {who && target === 'her' && <PocketBar />}
      {who && target !== 'signin' && <FollowHer />}
      {who && target !== 'signin' && <Announcement />}
      {who && target !== 'signin' && <CameraFeed card={screenCard} />}
      <TravellingMark />
    </>
  );
}
