// The page `bench_look` photographs, with no server behind it: `fetch` answers the look route from the bench fixture
// (`../fixtures.ts`). Query: `n` the bench's size (5, 11, 32), `piece` one piece's id for a look at that piece alone.
// Piece 5 is a second version of piece 3. `model=1` adds a 3D model, id 100, first; `image=1` adds an image, id 101, last.
// Built by `node harness/look/build.mjs <outdir>`, never into the app's bundle.
import { render } from 'preact';
import { LookPage } from '../../src/rooms/workshop/look/LookPage';
import '../../src/shell/motion';
import '../../src/styles/fonts';
import '../../src/styles/tokens.css';
import '../../src/shell/shell.css';
import '../../src/rooms/rooms.css';
import '../../src/rooms/her/chat.css';
import '../../src/rooms/chat/chat.css';
import '../../src/rooms/workshop/workshop.css';
import '../../src/rooms/workshop/pieces/chart.css';
import '../../src/rooms/workshop/pieces/interactive.css';
import '../../src/rooms/workshop/pieces/capture.css';
import '../../src/rooms/workshop/pieces/checklist.css';
import type { BenchPiece } from '../../src/api/types';
import { benchOf, KINDS, modelPiece } from '../fixtures';
import { paged } from '../shell/chats';
import { bracketGlb } from '../shell/glb';

const q = new URLSearchParams(location.search);
const bench = benchOf(Number(q.get('n') ?? 11));
const pieces: BenchPiece[] = bench.pieces.map((p) => ({ ...p, version_number: p.id === 5 ? 2 : 1, version_of: p.id === 5 ? 3 : null }));
if (q.get('model')) {
  const model = modelPiece(100, 1);
  const out = model.last_run!.run_output!;
  out.artifacts = [{ name: 'out/model.glb', size_bytes: 1200, media_type: 'model/gltf-binary', url: '/harness/model.glb', expires_at: null }];
  pieces.push({ ...model, placement: { ...model.placement, order: -1 }, version_number: 1, version_of: null });
}
if (q.get('image')) {
  pieces.push({ ...pieces[0]!, id: 101, kind: 'image', title: 'North wall photo', body: '', placement: { ...pieces[0]!.placement, order: 1000 },
    file: { name: 'wall.svg', url: '/wall.svg', media_type: 'image/svg+xml', size_bytes: 160, image: true } as BenchPiece['file'] });
}
// `page=calc|anim|broken` adds interactive pieces (`../shell/chats.ts`), `marked=1` as written from outside words.
pieces.push(...paged(q).map((x) => ({ ...x, placement: { ...pieces[0]!.placement, order: -1 }, version_of: null }) as BenchPiece));
const only = Number(q.get('piece') ?? 0);
const view = only ? { ...bench, pieces: pieces.filter((p) => p.id === only), links: [], shelf: [], recent: [] } : { ...bench, pieces };
const rules = { ...KINDS, kinds: [...KINDS.kinds, { name: 'image', family: 'large' as const, label: 'Image', max_chars: 0, format: 'plain' as const, language: null }] };

const real = window.fetch.bind(window);
window.fetch = (input, init) => {
  const path = new URL(input instanceof Request ? input.url : input, location.origin).pathname;
  if (path === '/harness/model.glb') return Promise.resolve(new Response(bracketGlb(), { headers: { 'content-type': 'model/gltf-binary' } }));
  if (path.startsWith('/api/look/')) return Promise.resolve(new Response(JSON.stringify({ view, rules }), { status: 200, headers: { 'content-type': 'application/json' } }));
  return real(input, init);
};

render(<LookPage token="harness" />, document.getElementById('app')!);
