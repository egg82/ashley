// The selected device, open in place below the grid: what it is, its touch controls (any member's), and the admin's:
// where a satellite is reached and locking the device out. A member sees those hatched, never hidden.
import type { ListedDevice } from '../../api/types';
import { ControlsEditor } from './ControlsEditor';
import { GlyphMark } from './DeviceTile';
import { Pins } from './Pins';
import { editing, isAdmin, selected } from './devices';
import { Revoke } from './Revoke';
import { Satellite } from './Satellite';
import { itDoes, kindOf, whoMark } from './sentence';
import { TouchControls } from './TouchControls';

export function DevicePanel({ d }: { d: ListedDevice }) {
  if (editing.value && d.takes_controls) return <ControlsEditor d={d} onClose={() => (editing.value = false)} />;
  const admin = isAdmin();
  const wired = d.form === 'house' || d.form === 'discord_server';
  return (
    <div class="panel dv dv-open">
      <div class="dv-top">
        <GlyphMark d={d} big />
        <div class="dv-head">
          <h2>{d.name}</h2>
          <span class="meta">{wired ? '' : `In the ${d.place.trim()} · `}{kindOf(d)}</span>
        </div>
        <button class="btn sm ghost" type="button" onClick={() => (selected.value = null)}>Close</button>
      </div>
      <div class="dv-cols">
        <section class="dv-sec">
          <span class="label">What it is</span>
          <dl class="dv-facts">
            <dt>Who it's for</dt><dd>{whoMark(d.audience)}</dd>
            <dt>It</dt><dd>{itDoes(d)}</dd>
            <dt>Last heard</dt><dd><span class="unk">Not recorded</span></dd>
          </dl>
        </section>
        {d.medium === 'text' && d.form === 'other' && <TouchControls key={d.id} d={d} />}
        {d.medium === 'text' && d.form === 'other' && <Pins key={`pins-${d.id}`} id={d.id} />}
        {d.medium === 'spoken' && (d.form === 'satellite' || d.form === 'other') && <Satellite key={d.id} d={d} admin={admin} />}
        {wired && (
          <section class="dv-sec">
            <span class="label">Its settings</span>
            <a class="btn sm ghost dv-link" href="/settings/connections">Connections › {d.form === 'house' ? 'Home Assistant' : 'Discord'}</a>
          </section>
        )}
        <Revoke key={d.id} d={d} admin={admin} />
      </div>
    </div>
  );
}
