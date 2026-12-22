// The projects list, at `/workshop`: Find's benches, every one, closed ones too. A project's own page is `/project/<id>`.
import { Find } from '../../components/parts/Find';
import { drawPart } from '../../components/parts/registry';
import { PERSON_SOURCES } from '../../session/parts';
import { HerMark } from '../../shell/her/HerMark';

export function WorkshopRoom() {
  return (
    <div class="ws">
      <div class="ws-list">
        <div class="mem-head">
          <h1>Workshop</h1>
          <span class="ws-dock"><HerMark size={30} /></span>
        </div>
        <Find source={PERSON_SOURCES.find!} card={(ref) => drawPart('person', PERSON_SOURCES, ref)} scope="benches" />
      </div>
    </div>
  );
}
