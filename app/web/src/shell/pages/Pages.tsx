// The pages that lay the Desk's parts out on their own: Find, the board, the house and the person's card. Each draws the
// parts as they are (`components/parts/registry.tsx`, `rooms/her/board`); only the layout is the page's.
import type { ComponentChildren } from 'preact';
import { useEffect } from 'preact/hooks';
import { Controls } from '../../components/parts/Controls';
import { drawPart } from '../../components/parts/registry';
import { watchHouse } from '../../session/house';
import { PERSON_SOURCES as SOURCES } from '../../session/parts';
import { housePrinters } from '../../session/printers';
import { person } from '../../session/session';
import { ThisScreen } from './ThisScreen';

function Page({ title, sub, children }: { title: string; sub: string; children: ComponentChildren }) {
  return (
    <div class="page">
      <header class="page-head"><h1>{title}</h1><p class="meta">{sub}</p></header>
      {children}
    </div>
  );
}

export function FindPage() {
  return <Page title="Find" sub="Across everything she holds: records, chats and projects.">{drawPart('find', SOURCES)}</Page>;
}

function Printers() {
  useEffect(() => housePrinters.watch(), []);
  const list = housePrinters.printers.value;
  if (!list?.length) return null;
  return (
    <section class="house-printers" aria-labelledby="house-printers">
      <h2 id="house-printers">3D printers</h2>
      <div class="house-printer-grid">
        {list.map((p) => <div key={p.printer_id} class="house-card">{drawPart('printer', SOURCES, p.printer_id)}</div>)}
      </div>
    </section>
  );
}

export function HousePage() {
  useEffect(() => watchHouse(), []);
  return (
    <div class="page house-page">
      <header class="page-head page-bar">
        <div><h1>The house</h1><p class="meta">Who’s home, what needs attention, and control without asking her.</p></div>
        <div class="page-tools">
          <a class="btn" href="/kiosk" target="_blank" rel="noopener">Hallway tablet view</a>
          <a class="btn" href="/settings/devices">Devices &amp; kiosks</a>
        </div>
      </header>
      <div class="house-pair">
        {drawPart('home', SOURCES)}
        {drawPart('weather', SOURCES)}
        {SOURCES.agenda.agenda.value?.connected !== false && drawPart('agenda', SOURCES)}
      </div>
      <div class="house-card house-attn">{drawPart('attention', SOURCES)}</div>
      <Controls source={SOURCES.controls} />
      <Printers />
    </div>
  );
}

export function YouPage() {
  const who = person.value;
  return (
    <div class="page you-page">
      <header class="page-head">
        <h1>What Ashley knows about you</h1>
        <p class="meta">{who ? `${who.name} · ` : ''}Only you can see your private notes.</p>
      </header>
      {who && drawPart('person', SOURCES, String(who.id))}
      <ThisScreen />
    </div>
  );
}
