// Her mark where a screen draws her: her state, away while she works elsewhere (`moves.ts`), and what waits on the person.
import { AshleyMark } from '../../components/AshleyMark';
import { waitingOn } from '../../session/work';
import { elsewhere } from './moves';
import { herState } from './state';

export function HerMark({ size }: { size: number }) {
  return <AshleyMark state={herState.value} size={size} away={elsewhere.value !== null} waiting={waitingOn.value} />;
}
