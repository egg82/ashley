// The workshop, at bearing 180: the benches she and the person make things on. `/workshop` is Find's benches (every
// bench, closed ones too), and `/workshop/<id>` one bench; moving between them stays in the room.
import { useLocation } from 'preact-iso';
import { Find } from '../../components/parts/Find';
import { drawPart } from '../../components/parts/registry';
import { PERSON_SOURCES } from '../../session/parts';
import { HerMark } from '../../shell/her/HerMark';
import { benchOf } from '../../shell/rooms';
import { BenchView } from './bench/BenchView';

export function WorkshopRoom() {
  const { path } = useLocation();
  const id = benchOf(path);
  return <div class="ws" key={id ?? 'list'}>{id === null ? <FindBenches /> : <BenchView id={id} />}</div>;
}

function FindBenches() {
  return (
    <div class="ws-list">
      <div class="mem-head">
        <h1>Workshop</h1>
        <span class="ws-dock"><HerMark size={30} /></span>
      </div>
      <Find source={PERSON_SOURCES.find!} card={(ref) => drawPart('person', PERSON_SOURCES, ref)} scope="benches" />
    </div>
  );
}
