// What a connection reaches, one line each (a mailbox or a calendar), saying which is which where it has both: its holder's
// own get a switch between shared with the household and kept; a household's are only named. A name is the household's text.
import { useId } from 'preact/hooks';
import type { ConnectionResource, HouseholdConnection } from '../../../api/types';
import { share } from '../connections';
import { sharedFor, whoOf } from '../who';
import { holderOf } from './sentence.ts';
import { inOrder, resourcesTerm } from './teeth.ts';

const KINDS: Record<ConnectionResource['kind'], string> = { mailbox: 'Mailbox', calendar: 'Calendar' };

function Switch({ c, r }: { c: HouseholdConnection; r: ConnectionResource }) {
  const id = useId();
  return (
    <label class="rr-switch" for={id}>
      <input id={id} type="checkbox" role="switch" checked={whoOf(r.shared) === 'household'} disabled={!c.can_change}
        onChange={(e) => { const to = sharedFor(r.shared, e.currentTarget.checked ? 'household' : 'me'); if (to !== null) void share(c, r, to); }} />
      <span class="meta">{r.shared ? 'Shared with household' : `Kept to ${holderOf(c)}`}</span>
    </label>
  );
}

export function Resources({ c }: { c: HouseholdConnection }) {
  if (c.resources.length === 0) return null;
  const mixed = resourcesTerm(c.resources) === 'Mailboxes and calendars';
  return (
    <ul class="rr-boxes">
      {inOrder(c.resources).map((r) => (
        <li key={`${r.kind} ${r.ref}`}>
          <span class="rr-box-name">{mixed && <span class="meta">{KINDS[r.kind]} · </span>}<bdi>{r.name}</bdi></span>
          {c.personal ? <Switch c={c} r={r} /> : null}
        </li>
      ))}
    </ul>
  );
}
