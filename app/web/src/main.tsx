import { render } from 'preact';
import { LocationProvider } from 'preact-iso';
import { Kiosk } from './kiosk/Kiosk';
import { LookPage } from './rooms/workshop/look/LookPage';
import './shell/motion';
import { Shell } from './shell/Shell';
import './styles/fonts';
import './styles/tokens.css';
import './shell/shell.css';
import './shell/frame/frame.css';
import './shell/pages/pages.css';
import './shell/setup/setup.css';
import './signin/signin.css';
import './rooms/rooms.css';
import './rooms/memory/memory.css';
import './components/parts/person.css';
import './components/parts/errand.css';
import './rooms/devices/devices.css';
import './rooms/devices/plan.css';
import './rooms/devices/controls.css';
import './rooms/devices/write.css';
import './rooms/household/household.css';
import './rooms/household/household-side.css';
import './rooms/connections/connections.css';
import './rooms/connections/pick/pick.css';
import './rooms/connections/reach/reach.css';
import './rooms/connections/catalogue/catalogue.css';
import './rooms/spend/spend.css';
import './rooms/her/chat.css';
import './rooms/her/desk.css';
import './rooms/her/home/home.css';
import './rooms/her/board/boardPage.css';
import './rooms/chat/chat.css';
import './rooms/workshop/workshop.css';
import './rooms/workshop/pieces/chart.css';
import './rooms/workshop/pieces/interactive.css';
import './rooms/workshop/pieces/capture.css';
import './rooms/workshop/pieces/checklist.css';
import './rooms/project/project.css';
import './kiosk/kiosk.css';
import './speech/announce.css';
import './camera/camera.css';
import './highlight/highlight.css';

// /look/<token> is the page a browser pod photographs for her (`bench_look`). /kiosk is a shared screen signed in as a device, outside the person shell. Elsewhere, links under /api/ (sign-in) are
// the server's, so the client router leaves them to the browser.
const root = document.getElementById('app')!;
const look = /^\/look\/([^/]+)\/?$/.exec(location.pathname);
if (look) {
  render(<LookPage token={decodeURIComponent(look[1]!)} />, root);
} else if (/^\/kiosk\/?$/.test(location.pathname)) {
  render(<Kiosk />, root);
} else {
  render(
    <LocationProvider scope={/^\/(?!api\/)/}>
      <Shell />
    </LocationProvider>,
    root,
  );
}
