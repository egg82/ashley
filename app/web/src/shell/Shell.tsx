// The app: the page the path names, drawn in place inside the frame. Until a person is signed in and she has answered,
// the page is the sign-in face; after that the path picks the page and a change of path swaps it.
import { effect } from '@preact/signals';
import { useLocation } from 'preact-iso';
import type { ComponentType } from 'preact';
import { useEffect } from 'preact/hooks';
import { closeLive, onResync, openLive } from '../session/live';
import { loadHousehold } from '../household/household';
import { load, person, status } from '../session/session';
import { watchBuild } from '../session/watch';
import { watchWork } from '../session/work';
import { loadingLines } from '../signin/LoadingLines';
import { reveal, revealed, unreveal } from '../signin/reveal';
import { pageMoved } from './her/moves';
import { AllChats } from '../rooms/chat/AllChats';
import { ChatRoom } from '../rooms/chat/ChatRoom';
import { ProjectRoom } from '../rooms/project/ProjectRoom';
import { ConnectionsRoom } from '../rooms/connections/ConnectionsRoom';
import { DevicesRoom } from '../rooms/devices/DevicesRoom';
import { HerRoom } from '../rooms/her/HerRoom';
import { HouseholdRoom } from '../rooms/household/HouseholdRoom';
import { MannerRoom } from '../rooms/household/MannerRoom';
import { SpendRoom } from '../rooms/spend/SpendRoom';
import { WorkshopRoom } from '../rooms/workshop/WorkshopRoom';
import { SigninRoom } from '../signin/SigninRoom';
import { ChatBench } from '../rooms/chat/ChatBench';
import { chatBenchOf, isChatList, NAV, roomForPath, type RoomId } from './rooms';
import { CameraFeed } from '../camera/CameraFeed';
import { screenCard } from '../camera/card';
import { Announcement } from '../speech/Announcement';
import { scrollToAnchor } from './anchor';
import { Frame } from './frame/Frame';
import { redirectFor } from './frame/redirects';
import { BoardPage } from '../rooms/her/board/BoardPage';
import { FindPage, HousePage, YouPage } from './pages/Pages';
import { NeedsRoom } from './setup/NeedsRoom';
import { SetupFrame } from './setup/SetupFrame';

const VIEWS: Record<RoomId, { view: ComponentType; label: string }> = {
  signin: { view: SigninRoom, label: 'Sign in' },
  her: { view: HerRoom, label: 'Home' },
  find: { view: FindPage, label: 'Find' },
  board: { view: BoardPage, label: 'Her board' },
  house: { view: HousePage, label: 'The house' },
  you: { view: YouPage, label: 'You' },
  workshop: { view: WorkshopRoom, label: 'Workshop' },
  project: { view: ProjectRoom, label: 'Project' },
  chat: { view: ChatRoom, label: 'Chat' },
  household: { view: HouseholdRoom, label: 'Household' },
  manner: { view: MannerRoom, label: 'Her' },
  devices: { view: DevicesRoom, label: 'Devices' },
  connections: { view: ConnectionsRoom, label: 'Connections' },
  spend: { view: SpendRoom, label: 'Usage' },
  needs: { view: NeedsRoom, label: 'Needs you' },
};

function inSetup(id: RoomId): boolean {
  return NAV.some((r) => r.id === id && r.group === 'settings');
}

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

export function Shell() {
  const { path, url, route } = useLocation();
  useEffect(() => void load(), []);
  useEffect(pageMoved, [path]);
  const moved = redirectFor(path, location.search, location.hash);
  useEffect(() => { if (moved) route(moved, true); }, [moved]);
  const who = person.value;
  const target: RoomId = status.value === 'signed-in' && revealed.value && who ? roomForPath(path).id : 'signin';
  const bare = target === 'chat' && chatBenchOf(path) !== null;
  const list = target === 'chat' && isChatList(path);
  const { view: View, label } = bare ? { view: ChatBench, label: 'Bench view' } : list ? { view: AllChats, label: 'All chats' } : VIEWS[target];
  useEffect(scrollToAnchor, [url, target]);
  if (moved) return null;
  const room = (
    <section key={target} class="room" data-room={target} aria-label={label}>
      {inSetup(target) ? <SetupFrame><View /></SetupFrame> : <View />}
    </section>
  );
  return (
    <>
      {who && target !== 'signin' && !bare ? <Frame person={who}>{room}</Frame> : room}
      {who && target !== 'signin' && <Announcement />}
      {who && target !== 'signin' && <CameraFeed card={screenCard} />}
    </>
  );
}
