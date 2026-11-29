// Devices, at bearing 070: the household's devices by room, the selected one open below them, and this browser's
// notifications and the person's linked accounts.
import { useEffect, useLayoutEffect, useRef } from 'preact/hooks';
import { herWord } from '../../shell/her/state';
import { dockIn } from '../../shell/her/dock';
import { reduced } from '../../shell/motion';
import { DevicePanel } from './DevicePanel';
import { AddDevice, TokenShown } from './AddDevice';
import { adding, devices, devicesState, isAdmin, leaveRoom, loadDevices, loadLinked, selected } from './devices';
import { LinkedAccounts } from './LinkedAccounts';
import { loadLights, loadSpeakers } from './controls';
import { loadPush } from './notifications';
import { roomsOf } from './plan';
import { RoomGroups } from './RoomGroups';
import { Notifications } from './PushPanel';

function Down({ failed }: { failed: boolean }) {
  return (
    <div class="panel set-down" role="alert">
      <span class="down-dock" data-dock />
      <div class="set-down-says">
        {!failed && <span class="her-word unreachable">{herWord.value}</span>}
        <b>{failed ? "The devices didn't load." : "Can't reach her right now."}</b>
        <button class="btn" type="button" onClick={() => void loadDevices()}>Try again</button>
      </div>
    </div>
  );
}

function Empty() {
  return (
    <div class="dv-solo">
      <div class="panel dv-empty">
        <b>No devices yet.</b>
        <p class="meta">A satellite, a screen or a Discord server she listens through shows up here once it is set up for this household.</p>
      </div>
      {adding.value === 'form' ? <AddDevice /> : adding.value ? <TokenShown shown={adding.value} /> : <button class="dt add" type="button" onClick={() => (adding.value = 'form')}>+ Add a device</button>}
    </div>
  );
}

/** What is open below the grid changed by a tap: bring it into view and name it to a screen reader. Not on arrival. */
function useOpenedInView(open: unknown) {
  const below = useRef<HTMLDivElement>(null);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    const heading = below.current?.querySelector<HTMLElement>('h2');
    if (!heading) return;
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
    below.current?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' });
  }, [open]);
  return below;
}

function Body() {
  const list = devices.value;
  const chosen = list.find((d) => d.id === selected.value);
  const below = useOpenedInView(adding.value === null ? chosen?.id : typeof adding.value === 'string' ? 'form' : 'token');
  return (
    <>
      <RoomGroups rooms={roomsOf(list)} />
      <div class="dv-below" ref={below}>
        {adding.value === 'form' ? <AddDevice /> : adding.value ? <TokenShown shown={adding.value} /> : chosen && <DevicePanel d={chosen} />}
      </div>
      <div class="dv-more">
        <Notifications />
        <LinkedAccounts />
      </div>
    </>
  );
}

export function DevicesRoom() {
  useEffect(() => {
    void loadPush();
    void loadDevices();
    void loadLights();
    if (isAdmin()) void loadSpeakers();
    void loadLinked();
    return leaveRoom;
  }, []);
  const here = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const room = here.current?.closest('.room');
    if (room && !room.classList.contains('leaving')) dockIn(room, false);
  }, []);
  const state = devicesState.value;
  const down = state === 'unreachable' || state === 'failed';
  return (
    <div class="set dvs" ref={here}>
      <div class="set-head">
        <h1>Devices</h1>
        {state === 'ready' && devices.value.length > 0 && <span class="meta">{devices.value.length} sign in · by room</span>}
        {state === 'ready' && devices.value.length > 0 && <span class="dv-heard meta">last heard: <span class="unk">not recorded</span></span>}
        {!down && <span class="set-dock" data-dock />}
      </div>
      {down && <><Down failed={state === 'failed'} /><div class="dv-solo"><Notifications /></div></>}
      {state === 'loading' && <p class="meta" role="status">Reading the devices…</p>}
      {state === 'ready' && (devices.value.length === 0 ? <><Empty /><div class="dv-solo"><Notifications /></div></> : <Body />)}
    </div>
  );
}
