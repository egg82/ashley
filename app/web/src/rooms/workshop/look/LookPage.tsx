// The page a browser pod photographs for `bench_look` (`/look/<token>`), outside the person shell: the bench, or one
// piece of it, as a column of results (`LookColumn.tsx`), with the kinds the same token carries. It is as tall as its
// pieces; the pod cuts the shot at `max_height` in `looks.json`. It marks the body `data-look="ready"` once fonts and
// images have loaded and every model's four-view sheet and diagram has drawn, which the pod waits for; a link that does
// not work says so and is never marked.
import { useEffect, useState } from 'preact/hooks';
import { getLook } from '../../../api/benches';
import type { LookPage as Page } from '../../../api/types';
import { allDrawn } from '../solid/drawing';
import { AsSheet, LookSide } from '../solid/sheet';
import { sideNamed } from '../solid/views';
import { LookColumn } from './LookColumn';

const frame = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

async function drawn(root: HTMLElement): Promise<void> {
  await document.fonts.ready;
  await Promise.all(Array.from(root.querySelectorAll('img')).map((i) => i.decode().catch(() => undefined)));
  await allDrawn();
  await frame();
  await frame();
}

export function LookPage({ token }: { token: string }) {
  const [page, setPage] = useState<Page | 'gone' | null>(null);
  useEffect(() => {
    getLook(token).then(setPage, () => setPage('gone'));
  }, [token]);
  useEffect(() => {
    const root = document.getElementById('app');
    if (!page || page === 'gone' || !root) return;
    void drawn(root).then(() => { document.body.dataset.look = 'ready'; });
  }, [page]);
  if (page === null) return <p class="chat-quiet meta">Reading…</p>;
  if (page === 'gone') return <p class="chat-quiet meta">This link no longer works.</p>;
  return (
    <AsSheet.Provider value={true}>
      <LookSide.Provider value={sideNamed(new URLSearchParams(location.search).get('view'))}>
        <div class="look-page">
          <LookColumn view={page.view} rules={page.rules} captures={page.captures} />
        </div>
      </LookSide.Provider>
    </AsSheet.Provider>
  );
}
