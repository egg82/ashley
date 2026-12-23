// "What turns a camera": for each camera she may look through, the device that moves it and, once one is picked, whether
// the picture runs against that device's own directions. Only a kind that declares the setting has the section.
import { Row } from './Row';
import type { House } from './house';
import { draft, edit, settings } from './state';
import { Switch } from './Switch';
import { flippedAxis, INVERT_PAN, INVERT_TILT, turning, TURNS, withDevice, type TurnLine } from './turns';

function Turn({ line }: { line: TurnLine }) {
  return (
    <div class="set-turn">
      <select class={`set-choice${line.device ? ' on' : ''}`} aria-label={`What turns ${line.name}`} value={line.device}
        onChange={(e) => edit(withDevice(draft.value, line.id, e.currentTarget.value))}>
        <option value="">Nothing turns it</option>
        {line.options.map((o) => <option key={o.device} value={o.device}>{o.name}</option>)}
      </select>
      {line.device && (
        <>
          <Switch label="Picture moves opposite to its left and right" checked={line.pan}
            onChange={() => edit(flippedAxis(draft.value, INVERT_PAN, line.id))} />
          <Switch label="Picture moves opposite to its up and down" checked={line.tilt}
            onChange={() => edit(flippedAxis(draft.value, INVERT_TILT, line.id))} />
        </>
      )}
    </div>
  );
}

export function TurnsSection({ house }: { house: House }) {
  const field = settings.value?.settings.find((s) => s.key === TURNS)?.field;
  if (field?.type !== 'device_per_entity') return null;
  const { note, lines } = turning(house, draft.value, field.domains[0] ?? '');
  return (
    <section class="panel cn-set">
      <div class="cn-set-head"><h2>What turns a camera</h2></div>
      <p class="cn-blurb">She can turn a camera only when a device is picked for it here.</p>
      {note && <p class="set-empty">{note}</p>}
      {lines.length > 0 && (
        <ul class="set-rows">
          {lines.map((l) => (
            <Row key={l.id} name={l.name} sub={l.sub} note={l.missing ? 'Not found there right now' : null}>
              <Turn line={l} />
            </Row>
          ))}
        </ul>
      )}
    </section>
  );
}
