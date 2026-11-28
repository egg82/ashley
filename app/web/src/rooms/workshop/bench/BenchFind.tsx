// Find on the bench: a button in the bar that opens the part under it. Asking her goes to this bench's talk, since that
// is where the person is talking to her; following a bench or piece frames it on the canvas.
import { drawPart } from '../../../components/parts/registry';
import { findSource } from '../../../session/find';
import { PERSON_SOURCES } from '../../../session/parts';
import { sendTalk } from '../model/talk';

const SOURCES = { ...PERSON_SOURCES, find: findSource((words) => void sendTalk(words)) };

export function BenchFind() {
  return (
    <details class="bench-find">
      <summary class="btn sm ghost">Find</summary>
      <div class="panel bench-find-panel">{drawPart('find', SOURCES)}</div>
    </details>
  );
}
