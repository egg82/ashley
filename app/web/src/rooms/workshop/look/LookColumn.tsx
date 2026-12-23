// The bench as a look photographs it: its goal, then each live piece in bench order, drawn read-only as the chat view
// draws a result (`chat/PieceFrame.tsx`). A piece another one is a version of is left out.
import type { BenchPiece, LookPage } from '../../../api/types';
import { PieceFrame, VersionChip } from '../../chat/PieceFrame';
import { ordered } from '../model/layout';
import { Captured, Photographed, Plan } from '../pieces/plan';
import { PieceBody } from '../pieces/renderers';

export function LookColumn({ view, rules, captures }: LookPage) {
  const held = new Map([...view.shelf, ...view.pieces].map((p) => [p.id, p]));
  const superseded = new Set(view.pieces.map((p) => p.version_of));
  const shown = ordered(view.pieces).filter((p) => !superseded.has(p.id));
  const chip = (p: BenchPiece) => {
    if (p.version_number <= 1) return null;
    const older = p.version_of === null ? undefined : held.get(p.version_of);
    return <VersionChip number={p.version_number} from={older && `from v${older.version_number}`} />;
  };
  const plan = { find: (id: number) => { const p = held.get(id); return p && { title: p.title }; } };
  return (
    <div class="chat-col">
      <header class="look-goal">
        <h1>{view.bench.title}</h1>
        <span class="meta">{shown.length === 1 ? '1 piece' : `${shown.length} pieces`}</span>
      </header>
      <Photographed.Provider value={true}><Captured.Provider value={captures}>
        <Plan.Provider value={plan}>
          <div class="chat-results">
            {shown.map((p) => {
              const kind = rules.kinds.find((k) => k.name === p.kind);
              return (
                <PieceFrame key={p.id} piece={p} kind={kind} chips={chip(p)}>
                  <PieceBody bench={view.bench.id} piece={p} kind={kind} closed />
                </PieceFrame>
              );
            })}
          </div>
        </Plan.Provider>
      </Captured.Provider></Photographed.Provider>
    </div>
  );
}
