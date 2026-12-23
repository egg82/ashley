// Every kind of result with no server behind it: each sample (`samples.ts`) in the chat's frame, and as a Results tile. The
// kinds are the server's own `kinds.json`, so a kind with no sample is named in red at the top. Query: `kinds` a comma list
// to show only those, `large=1` each body as the large view draws it, `bench=1` as the bench view's stage does.
// Built by `node harness/pieces/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import listed from '../../../ashley/workshop/kinds.json';
import type { BenchDetail, BenchPiece, PieceKind } from '../../src/api/types';
import { bench } from '../../src/rooms/chat/openChat';
import { PieceFrame, VersionChip } from '../../src/rooms/chat/PieceFrame';
import { ResultControls } from '../../src/rooms/chat/ResultControls';
import { SavedThumb } from '../../src/rooms/saved/SavedThumb';
import { thumbOf } from '../../src/rooms/saved/thumb';
import { rules } from '../../src/rooms/workshop/model/benches';
import { Plan } from '../../src/rooms/workshop/pieces/plan';
import { PieceBody } from '../../src/rooms/workshop/pieces/renderers';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/shell/frame/frame.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/her/chat.css';
import '../../src/rooms/chat/chat.css';
import '../../src/rooms/project/project.css';
import '../../src/rooms/workshop/workshop.css';
import '../../src/rooms/workshop/pieces/chart.css';
import '../../src/rooms/workshop/pieces/interactive.css';
import '../../src/rooms/workshop/pieces/capture.css';
import '../../src/rooms/workshop/pieces/checklist.css';
import '../../src/highlight/highlight.css';
import { benchOf, KINDS } from '../fixtures';
import { bracketGlb } from '../shell/glb';
import './gallery.css';
import { SAMPLES } from './samples';

const q = new URLSearchParams(location.search);
const only = q.get('kinds')?.split(',');
const kinds = Object.entries(listed).map(([name, k]) => ({ language: null, ...k, name }) as unknown as PieceKind);
rules.value = { ...KINDS, kinds };
bench.value = { ...benchOf(1), pieces: SAMPLES.map((s) => s.piece) } as BenchDetail;

const SCREEN = '> Read the pin map, then check the pull-down.\n\n● Read(firmware/pins.py)\n  ⎿ 42 lines\n\n● GPIO 4 has no pull-down, so the pump can twitch\n  while the board boots. Adding one in software.\n\n✻ Checking…';
const SCREENS: Record<string, object> = {
  1: { state: 'live', status: 'working', text: SCREEN, truncated: true }, 2: { state: 'unreachable', status: null, text: '', truncated: false }, 3: { state: 'gone', status: null, text: '', truncated: false },
};
const ASKING = '● Bash(esptool write_flash)\n\n Do you want to proceed?\n ❯ 1. Yes\n   2. No, and tell Claude what to do differently';
const LONG = `$ ${'esptool --chip esp32 --port /dev/ttyUSB0 --baud 460800 '.repeat(6)}\n${'0123456789abcdef'.repeat(24)}\n<img src=x onerror=alert(1)> stays text`;
const live = (status: string, text: string) => ({ state: 'live', status, text, truncated: true });
const JOB_SCREENS: Record<string, object> = { 11: live('working', SCREEN), 12: live('blocked', ASKING), 13: SCREENS[2]!, 14: SCREENS[3]!, 15: live('working', LONG) };
const real = window.fetch.bind(window);
window.fetch = (input, init) => {
  const path = new URL(input instanceof Request ? input.url : input, location.origin).pathname;
  if (path === '/harness/model.glb') return Promise.resolve(new Response(bracketGlb(), { headers: { 'content-type': 'model/gltf-binary' } }));
  const session = /sessions\/.*(\d)\/screen$/.exec(path);
  if (session) return Promise.resolve(Response.json({ digest: 'd', again_ms: 60_000, ...SCREENS[session[1]!] }));
  const job = /jobs\/(\d+)\/screen$/.exec(path);
  if (job) return Promise.resolve(Response.json({ digest: 'd', again_ms: 60_000, ...JOB_SCREENS[job[1]!] }));
  return real(input, init);
};

const reread = () => Promise.resolve();

function Body({ piece, kind }: { piece: BenchPiece; kind: PieceKind | undefined }) {
  return (
    <>
      <PieceBody bench={1} piece={piece} kind={kind} />
      <ResultControls bench={1} piece={piece} kind={kind} closed={false} reread={reread} />
    </>
  );
}

function Sampled({ state, piece }: { state: string; piece: BenchPiece }) {
  const kind = kinds.find((k) => k.name === piece.kind);
  if (q.get('large')) return <div class="chat-large-body"><Body piece={piece} kind={kind} /></div>;
  if (q.get('bench')) return <div class="gb-stage"><Body piece={piece} kind={kind} /></div>;
  return (
    <div class="gal-row">
      <PieceFrame piece={piece} kind={kind} chips={<VersionChip number={1} from={null} />} tools={<button class="btn sm ghost" type="button">Save</button>}
        action={<button class="linkish" type="button">Continue from v1</button>}>
        <Body piece={piece} kind={kind} />
      </PieceFrame>
      <div class="saved-open pj-result">
        <SavedThumb thumb={thumbOf(piece, kind)} kind={kind} />
        <b>{piece.title}</b>
        <small>{`${kind?.label ?? piece.kind} · ${state}`}</small>
      </div>
    </div>
  );
}

const plan = { find: (id: number) => { const s = SAMPLES.find((x) => x.piece.id === id); return s && { title: s.piece.title, go: () => {} }; } };
const shown = SAMPLES.filter((s) => !only || only.includes(s.piece.kind));
const missing = kinds.filter((k) => k.family !== 'screen' && !SAMPLES.some((s) => s.piece.kind === k.name));
render(
  <Plan.Provider value={plan}><div class="gallery chat-room">
    {missing.length > 0 && <p class="gal-missing" role="alert">No sample: {missing.map((k) => k.name).join(', ')}</p>}
    {shown.map((s) => <section key={s.piece.id} data-sample={`${s.piece.kind}-${s.state}`}><h2 class="gal-name">{s.piece.kind} · {s.state}</h2><Sampled {...s} /></section>)}
  </div></Plan.Provider>, document.getElementById('app')!);
