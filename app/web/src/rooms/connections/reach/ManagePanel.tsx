// The opened row: what the connection is and holds, who holds it and whether that can move, what it reaches, its settings edited in place,
// and the actions on it. Removing opens its own confirmation in place of the actions.
import type { ComponentChildren } from 'preact';
import type { ConnectionKindInfo, HouseholdConnection } from '../../../api/types';
import { AsksFirst } from '../../household/AsksFirst';
import { person } from '../../../session/session';
import { move } from '../connections';
import { DiscordPick } from '../pick/DiscordPick';
import { HousePick } from '../pick/HousePick';
import { openRename } from '../picking';
import { accounts } from '../proton';
import { stateOf } from '../protonSteps';
import { runFix, replaceWords } from './fixes.ts';
import { holdsLine, stayReason } from './holder.ts';
import { scopeLabel } from './needs.ts';
import { RemoveConfirm } from './RemoveConfirm';
import { Resources } from './Resources';
import { hostOf, holderOf } from './sentence.ts';
import { SettingsEditor } from '../settings/SettingsEditor';
import { SettingsHistory } from './SettingsHistory';
import { resourcesTerm } from './teeth.ts';
import { removing, startRemoving } from './state';

function Item({ term, children }: { term: string; children: ComponentChildren }) {
  return <div class="rr-item"><dt class="label">{term}</dt><dd>{children}</dd></div>;
}

function Address({ c, kind }: { c: HouseholdConnection; kind: ConnectionKindInfo }) {
  if (kind.connect === 'bridge') return <Item term="Account">{stateOf(accounts.value.get(c.id)) ?? <span class="unk">not read</span>}</Item>;
  const pinned = c.base_url.includes('#sha256=');
  return <Item term="Address"><span class="rr-mono">{kind.takes_address ? c.base_url.replace(/#.*$/, '') : hostOf(c.base_url)}</span>{pinned && <span class="meta"> · pinned to one certificate</span>}</Item>;
}

function About({ c }: { c: HouseholdConnection }) {
  return c.description ? <Item term="About">{c.description}</Item> : null;
}

function Held({ c, kind }: { c: HouseholdConnection; kind: ConnectionKindInfo }) {
  const why = stayReason(c, kind);
  return (
    <Item term="Held by">
      <div><b>{c.personal ? `${holderOf(c)} alone` : 'The household'}</b> <span class="meta">· {holdsLine(c)}</span></div>
      <div class="dc-act">
        {c.can_hand_over && <button class="btn sm" type="button" onClick={() => void move(c, 'household')}>Hand to the household</button>}
        {c.can_take_back && <button class="btn sm" type="button" onClick={() => void move(c, 'person')}>Take back</button>}
        {why && <span class="meta">{why}</span>}
      </div>
    </Item>
  );
}

function Access({ c }: { c: HouseholdConnection }) {
  if (c.scopes.length === 0 && c.missing_scopes.length === 0) return null;
  return (
    <Item term="Access">
      <span class="rr-chips">
        {c.scopes.map((s) => <span key={s} class="rr-chip" title={s}>{scopeLabel(s)}</span>)}
        {c.missing_scopes.map((s) => <span key={s} class="rr-chip missing" title={s}>{scopeLabel(s)} · not granted</span>)}
      </span>
    </Item>
  );
}

function Actions({ c, kind }: { c: HouseholdConnection; kind: ConnectionKindInfo }) {
  if (!c.can_change) return <p class="meta">Only {holderOf(c)} can change this.</p>;
  const replace = replaceWords(kind);
  return (
    <div class="dc-act rr-actions">
      <button class="btn sm" type="button" disabled={replace.fix === 'oauth' && !kind.set_up} onClick={() => runFix(replace.fix, c, kind)}>{replace.label}</button>
      <button class="btn sm" type="button" onClick={() => openRename(c)}>{kind.takes_description ? 'Edit' : 'Rename'}</button>
      <button class="btn sm danger" type="button" onClick={() => startRemoving(c.id)}>Remove…</button>
    </div>
  );
}

export function ManagePanel({ c, kind }: { c: HouseholdConnection; kind: ConnectionKindInfo }) {
  return (
    <div class="rr-manage-panel" id={`m${c.id}`}>
      <dl class="panel rr-items">
        <Address c={c} kind={kind} />
        {kind.secret_noun && <Item term="Secret"><span class="meta">Saved. It can’t be shown again.</span></Item>}
        <About c={c} />
        <Held c={c} kind={kind} />
        <Access c={c} />
        {c.resources.length > 0 && <Item term={resourcesTerm(c.resources)}><Resources c={c} /></Item>}
      </dl>
      <AsksFirst connection={c.id} heading="Asks first" />
      {kind.has_settings && (!c.personal || !kind.holders.includes('household')) && (
        <section class="rr-settings" aria-label="Settings">
          <h3 class="label">Settings</h3>
          <SettingsEditor id={c.id} />
          <SettingsHistory id={c.id} />
        </section>
      )}
      {!c.personal && (c.kind === 'discord' || c.kind === 'home_assistant') && (
        <section class="rr-settings" aria-label="Which device">
          {c.kind === 'discord' ? <DiscordPick id={c.id} admin={person.value?.admin === true} /> : <HousePick id={c.id} admin={person.value?.admin === true} />}
        </section>
      )}
      {removing.value === c.id ? <RemoveConfirm c={c} kind={kind} /> : <Actions c={c} kind={kind} />}
    </div>
  );
}
