// The pages that lay the Desk's parts out on their own: Find, the board, the house and the person's card. Each draws the
// parts as they are (`components/parts/registry.tsx`, `rooms/her/board`); only the layout is the page's.
import type { ComponentChildren } from 'preact';
import { useEffect } from 'preact/hooks';
import { Controls } from '../../components/parts/Controls';
import { drawPart } from '../../components/parts/registry';
import { Board } from '../../rooms/her/board/Board';
import { Today } from '../../rooms/her/desk/Today';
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

export function BoardPage() {
  return <Page title="Her board" sub="What waits on you, what she is doing, and what she did on her own."><Board open={null} /></Page>;
}

function Printers() {
  useEffect(() => housePrinters.watch(), []);
  const list = housePrinters.printers.value;
  return <>{list?.map((p) => <div key={p.printer_id}>{drawPart('printer', SOURCES, p.printer_id)}</div>)}</>;
}

export function HousePage() {
  useEffect(() => watchHouse(), []);
  return (
    <Page title="The house" sub="Who’s home, what needs attention, and control without asking her.">
      <div class="page-grid house">
        {drawPart('home', SOURCES)}
        <Today />
      </div>
      <div class="house">
        {drawPart('attention', SOURCES)}
        <Printers />
        <Controls source={SOURCES.controls} />
      </div>
    </Page>
  );
}

export function YouPage() {
  const who = person.value;
  return (
    <Page title="You" sub="What she knows about you, and this screen.">
      {who && drawPart('person', SOURCES, String(who.id))}
      <ThisScreen />
    </Page>
  );
}
