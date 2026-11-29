// The workshop, at bearing 180: the benches she and the person make things on. `/workshop` is Find's benches (every
// bench, closed ones too), and `/workshop/<id>` one bench; moving between them stays in the room.
import { useLocation } from 'preact-iso';
import { useLayoutEffect, useRef } from 'preact/hooks';
import { Find } from '../../components/parts/Find';
import { drawPart } from '../../components/parts/registry';
import { PERSON_SOURCES } from '../../session/parts';
import { redock } from '../../shell/her/dock';
import { benchOf } from '../../shell/rooms';
import { BenchView } from './bench/BenchView';

export function WorkshopRoom() {
  const { path } = useLocation();
  const id = benchOf(path);
  // The shell docks her when the room is entered; moving between the benches and a bench inside it docks her again.
  const entered = useRef(false);
  useLayoutEffect(() => {
    if (entered.current) redock(false);
    entered.current = true;
  }, [id]);
  return <div class="ws" key={id ?? 'list'}>{id === null ? <FindBenches /> : <BenchView id={id} />}</div>;
}

function FindBenches() {
  return (
    <div class="ws-list">
      <div class="mem-head">
        <h1>Workshop</h1>
        <span class="ws-dock" data-dock />
      </div>
      <Find source={PERSON_SOURCES.find!} card={(ref) => drawPart('person', PERSON_SOURCES, ref)} scope="benches" />
    </div>
  );
}
