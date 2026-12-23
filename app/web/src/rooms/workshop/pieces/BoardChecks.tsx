// The board of a circuit run, judged by the app: whether it passed, every minimum it was checked at below KiCad's own, what
// stopped it, the rules it broke (errors shown, warnings folded) and what the run did not find out.
import type { CircuitBoard } from '../../../api/types';
import { boardTone, boardTally, boardVerdict, loweredTexts, stoppedText, unknownTexts } from './boardFacts';
import { splitRules } from './circuitFacts';
import { Rule } from './RuleRow';

function Stopped({ name, on }: { name: string; on: string | null }) {
  return (
    <li class="mcheck" data-verdict="fail">
      <span class="mcheck-v">error</span>
      <span class="mcheck-name">{name}</span>
      {on && <span class="mcheck-on meta">{on}</span>}
    </li>
  );
}

function Failures({ board }: { board: CircuitBoard }) {
  const why = board.board_not_done;
  if (!why.length) return null;
  const errors = [board.design_rules, board.parity].flatMap((c) => splitRules(c?.broken ?? []).errors);
  return (
    <ul>
      {board.stopped_by && <Stopped name={stoppedText(board.stopped_by)} on={board.stopped_detail} />}
      {why.includes('unrouted') && board.stopped_by !== 'unrouted' && <Stopped name="Connections with no track" on={`${board.unrouted} left`} />}
      {errors.map((r) => <Rule key={r.rule} rule={r} />)}
      {why.includes('connectivity') && (
        <Stopped name="The board differs from the schematic" on={`of ${board.joined_nets} nets, ${board.schematic_only} only in the schematic, ${board.board_only} only on the board`} />
      )}
    </ul>
  );
}

export function BoardChecks({ board }: { board: CircuitBoard }) {
  const others = [board.design_rules, board.parity].flatMap((c) => splitRules(c?.broken ?? []).others);
  const unknown = unknownTexts(board);
  const sum = boardTally(board);
  return (
    <>
      <p class="cverdict" data-done={boardTone(board)}>{boardVerdict(board)}</p>
      {loweredTexts(board).map((t) => <p key={t} class="cwhy clowered">{t}</p>)}
      <Failures board={board} />
      {unknown.length > 0 && <p class="cwhy">Not known: {unknown.join(', ')}.</p>}
      {others.length > 0 ? (
        <details class="pfold">
          <summary class="meta">{sum}</summary>
          <ul>{others.map((r) => <Rule key={`${r.severity} ${r.rule}`} rule={r} />)}</ul>
        </details>
      ) : (
        sum && <p class="mchecks-sum meta">{sum}</p>
      )}
    </>
  );
}
