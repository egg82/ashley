// One board row: what it is, what started it when she did it on her own (↳), when it last moved, and what the person
// can do with it from here. What a pressed action did, or why it did not, shows under the row. A row whose item opens a
// part (an errand's card) opens it under the row, or wherever the board's screen says (`openPart`).
import type { ComponentChildren } from 'preact';
import { useState } from 'preact/hooks';
import { agreeTo } from '../../../api/agree';
import { cancelWatch, pauseWatch, resumeWatch, undoAction } from '../../../api/board';
import { ApiError, cancelReminder } from '../../../api/client';
import { drawPart } from '../../../components/parts/registry';
import { readGlance } from '../../../session/house';
import { PERSON_SOURCES } from '../../../session/parts';
import { load as reloadSession } from '../../../session/session';
import { moment } from '../../memory/facts';
import { whyNotAgreed } from '../agreeWhy';
import { loadWork } from '../../../session/work';
import { KIND_WORD, where } from '../workRows';
import type { WorkItem } from '../../../api/types';
import { offers, undoneWord, undoResult, whyNot, type Offer } from './offers';
import { Icon, type IconName } from '../../../shell/frame/Icon';
import { MethodForm } from './ReminderForms';

type Done = { note: string | null; alert: boolean };

function useAct() {
  const [state, setState] = useState<Done & { working: boolean }>({ working: false, note: null, alert: false });
  const run = async (work: () => Promise<string | null>, why: (status?: number, code?: string) => string = whyNot) => {
    setState({ working: true, note: null, alert: false });
    try {
      setState({ working: false, note: await work(), alert: false });
      void readGlance();
      await loadWork();
    } catch (error) {
      const status = error instanceof ApiError ? error.status : undefined;
      if (status === 401) void reloadSession();
      setState({ working: false, note: why(status, error instanceof ApiError ? error.code : undefined), alert: true });
      if (status === 404 || status === 409) void loadWork();
    }
  };
  return { ...state, run };
}

function focusComposer(): void {
  document.querySelector<HTMLTextAreaElement>('.her-room .compose textarea')?.focus();
}

function Action({ offer, act, onOpen }: { offer: Offer; act: ReturnType<typeof useAct>; onOpen: () => void }) {
  const busy = act.working;
  switch (offer.kind) {
    case 'agree':
      return <button class="agree-btn b-agree" type="button" disabled={busy} onClick={() => void act.run(async () => {
        await agreeTo({ proposal_id: offer.proposal });
        return null;
      }, whyNotAgreed)}>{busy ? 'Agreeing…' : 'Agree'}</button>;
    case 'reply':
      return offer.here ? <button class="btn sm ghost" type="button" onClick={focusComposer}>Reply</button> : null;
    case 'pause':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () => {
        await pauseWatch(offer.watch);
        return null;
      })}>{busy ? 'Pausing…' : 'Pause'}</button>;
    case 'resume':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () => {
        await resumeWatch(offer.watch);
        return null;
      })}>{busy ? 'Resuming…' : 'Resume'}</button>;
    case 'cancel':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () => {
        await cancelWatch(offer.watch);
        return null;
      })}>{busy ? 'Cancelling…' : 'Cancel'}</button>;
    case 'open':
      return <a class="btn sm ghost" href={offer.path}>{offer.act}</a>;
    case 'method':
      return <button class="btn sm ghost" type="button" onClick={onOpen}>{offer.current ? 'Method' : 'Make errand'}</button>;
    case 'cancel_reminder':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () => {
        await cancelReminder(offer.reminder);
        return null;
      })}>{offer.fired ? 'Dismiss' : 'Cancel'}</button>;
    case 'undo':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () =>
        undoResult((await undoAction(offer.action)).how))}>{busy ? 'Undoing…' : 'Undo'}</button>;
    case 'stop':
      return <button class="btn sm ghost" type="button" disabled={busy} onClick={() => void act.run(async () =>
        undoResult((await undoAction(offer.action)).how, true))}>{busy ? 'Cancelling…' : 'Cancel'}</button>;
  }
}

function Sub({ item }: { item: WorkItem }) {
  const undone = undoneWord(item);
  const kind = item.kind === 'action' || item.kind === 'proposal' ? null : KIND_WORD[item.kind];
  return (
    <div class="meta b-sub">
      {kind && `${kind} · `}{item.state === 'stopped' ? 'Stopped · ' : item.state === 'on_hold' ? 'On hold · ' : ''}{moment(item.at)}
      {undone && <span class={`b-undone ${item.undone?.how ?? ''}`}> · {undone}</span>}
    </div>
  );
}

/** Opens part `part` drawn by `ref` somewhere other than under the row. */
export type OpenPart = (part: string, ref: string) => void;

function Title({ item, opened, onPart }: { item: WorkItem; opened: boolean; onPart: OpenPart }) {
  const place = where(item);
  if (place && 'link' in place) return <a class="b-title" href={place.link}>{item.title}</a>;
  if (!place) return <span class="b-title">{item.title}</span>;
  return <button class="b-title b-opens" type="button" aria-expanded={opened} onClick={() => onPart(place.part, place.ref)}>{item.title}</button>;
}

const TILE: Partial<Record<WorkItem['kind'], IconName>> = { proposal: 'chat', watch: 'find', bench: 'folder', action: 'check', errand: 'clock', open_errand: 'clock', reminder: 'clock', standing_errand: 'clock', kept_quiet: 'bell', signin_waiting: 'person', satellite_host: 'screen' };

/** The icon tile for what kind of thing a row is; a kind with no icon draws none. */
function Tile({ kind }: { kind: WorkItem['kind'] }) {
  const name = TILE[kind];
  return name ? <span class="b-tile"><Icon name={name} /></span> : null;
}

export function BoardRow({ item, cause, open, extra, openPart, tile }: { item: WorkItem; cause: string | null; open: number | null; extra?: ComponentChildren; openPart?: OpenPart; tile?: boolean }) {
  const act = useAct();
  const [opened, setOpened] = useState<Offer['kind'] | 'part' | null>(null);
  const place = where(item);
  const part = place && 'part' in place ? place : null;
  const shown = offers(item, open);
  return (
    <li class={`b-row${item.undone && item.undone.how !== 'waiting_on_you' ? ' undone' : ''}`}>
      <div class="b-top">
        {tile && <Tile kind={item.kind} />}
        <div class="b-t">
          <Title item={item} opened={opened === 'part'} onPart={openPart ?? (() => setOpened(opened === 'part' ? null : 'part'))} />
          {cause && <div class="b-cause"><span aria-hidden="true">↳ </span>{cause}</div>}
          <Sub item={item} />
          {shown.some((o) => o.kind === 'reply' && !o.here) && <div class="meta b-elsewhere">Reply to her where she asked</div>}
        </div>
        {shown.some((o) => o.kind !== 'reply' || o.here) && <div class="b-acts">{shown.map((o) => <Action key={o.kind} offer={o} act={act} onOpen={() => setOpened(opened === o.kind ? null : o.kind)} />)}</div>}
      </div>
      {opened === 'method' && <MethodForm id={item.id} current={item.method ?? null} onDone={() => setOpened(null)} />}
      {opened === 'part' && part && <div class="b-part">{drawPart(part.part, PERSON_SOURCES, part.ref)}</div>}
      {extra}
      {act.note && <p class={`b-note${act.alert ? ' alert' : ''}`} role={act.alert ? 'alert' : 'status'}>{act.note}</p>}
    </li>
  );
}
