// The kiosk at /kiosk: a shared screen paired as a device, outside the person shell. A head with the clock (or, on a
// screen she arranged, only her state), then cards on four columns: who is home, the controls, today and tomorrow, and the
// conversation. When she has arranged the screen, the pieces she chose are the cards (`Board`); a layout that cannot be
// read or is not whole leaves the fixed page above. An unpaired screen shows the pairing form.
import { useEffect } from 'preact/hooks';
import { AshleyMark } from '../components/AshleyMark';
import { ArrangeButton, ArrangeNote } from './ArrangeParts';
import { arranging, leave, picked, touched } from './arrange';
import { cancel } from './drag';
import { CameraFeed } from '../camera/CameraFeed';
import { kioskCard } from '../camera/card';
import { Announcement } from '../speech/Announcement';
import { Board } from './Board';
import { Clock } from '../components/parts/Clock';
import { Controls } from '../components/parts/Controls';
import { Home } from '../components/parts/Home';
import { Glance } from './Glance';
import { kioskControls, kioskHome } from './sources';
import { layout, mark, pairing, start, startFeed, startPolling } from './state';
import { Pairing } from './Pairing';
import { Talk } from './Talk';

const WORD = { idle: 'idle', listening: 'listening', thinking: 'thinking', speaking: 'speaking', unreachable: "can't reach her" };

// The head: the clock on the fixed page, a line saying what the screen is, and her state with her mark.
function Head({ clock, arrange = false }: { clock: boolean; arrange?: boolean }) {
  const state = mark.value;
  return (
    <header class="k-head">
      {clock && <Clock />}
      <small class="k-note">Shared screen · nothing private here</small>
      {arrange && <ArrangeButton />}
      <div class="k-her k-drift">
        <span class={`pill her-word${state === 'unreachable' ? ' unreachable' : ''}`}>{WORD[state]}</span>
        <AshleyMark state={state} size={56} />
      </div>
    </header>
  );
}

// The doorbell takeover's own slot: full screen over the arrangement while the camera's feed is up. Her mark sits in
// the lower-left corner, `data-face`, where her face goes later. The arrangement stays under it as server state.
function Takeover() {
  const up = kioskCard.showing.value !== null;
  // A drag under the takeover would move what nobody can see.
  useEffect(() => { if (up) cancel(); }, [up]);
  return (
    <div class="k-takeover" data-open={up ? '' : undefined}>
      <div class="k-takeover-slot" data-interrupt />
      {up && <div class="k-takeover-face" data-face><AshleyMark state={mark.value} size={104} /></div>}
      <CameraFeed card={kioskCard} />
    </div>
  );
}

function Down() {
  return (
    <div class="k-pair">
      <div class="panel k-pair-card">
        <AshleyMark state="unreachable" size={96} />
        <h1>Can't reach her</h1>
        <button class="btn" type="button" onClick={() => void start()}>Try again</button>
      </div>
    </div>
  );
}

export function Kiosk() {
  useEffect(() => {
    document.documentElement.dataset.room = 'kiosk';
    void start();
    return startPolling();
  }, []);
  const state = pairing.value;
  const paired = state === 'paired';
  useEffect(() => (paired ? startFeed() : undefined), [paired]);
  if (state === 'checking') return <div class="kiosk k-checking"><AshleyMark state="thinking" size={96} /></div>;
  if (state === 'unpaired') return <Pairing />;
  if (state === 'unreachable') return <Down />;
  const arranged = layout.value;
  if (arranged)
    return (
      <main class="kiosk k-laid" onPointerDown={touched} onKeyDown={(e) => { touched(); if (e.key === 'Escape') { if (picked.value === null) leave(); else picked.value = null; } }}>
        <Head clock={false} arrange={arranged.arrange_idle_s !== null} />
        <Board layout={arranged} />
        {arranging.value && <ArrangeNote />}
        <Announcement />
        <Takeover />
      </main>
    );
  return (
    <main class="kiosk">
      <Head clock />
      <div class="k-deck">
        <div class="k-p k-c-home"><Home source={kioskHome} /></div>
        <div class="k-p k-c-controls"><Controls source={kioskControls} /></div>
        <div class="k-p k-c-agenda"><Glance /></div>
        <div class="k-p k-c-talk"><Talk /></div>
      </div>
      <Announcement />
      <Takeover />
    </main>
  );
}
