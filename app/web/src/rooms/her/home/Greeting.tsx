// Home's head: the greeting, and one line of what is true now, counted from the board's lanes and the house's attention.
// A count that cannot be read says "unknown"; it is never a number she made up.
import { attentionView } from '../../../components/parts/attentionView';
import { houseAttention } from '../../../session/house';
import { person } from '../../../session/session';
import { work, workState } from '../../../session/work';
import { HerMark } from '../../../shell/her/HerMark';
import { herState, herWord } from '../../../shell/her/state';
import { greeting, houseLine, laneCounts } from './homeView';

const Count = ({ n, unit }: { n: number | null; unit: string }) =>
  n === null ? <><span class="unk">unknown</span> {unit}</> : <>{n} {unit}</>;

function Summary() {
  const items = work.value;
  const { waiting, doing } = laneCounts(items, workState.value === 'ready' || items.length > 0);
  const view = attentionView(houseAttention.attention.value);
  const house = houseLine(view.needs.filter((n) => n.key !== 'waiting').length,
    view.unknown.filter((u) => u.key !== 'waiting').map((u) => u.text));
  return (
    <p class="home-summary">
      <Count n={waiting} unit="waiting on you" />. She's doing <Count n={doing} unit="now" />. The house:{' '}
      {house.said === null ? <span class="unk">{house.unread}</span> : <>{house.said}{house.unread && <span class="meta"> ({house.unread})</span>}</>}.
    </p>
  );
}

export function Greeting() {
  const her = herState.value;
  return (
    <header class="home-greet">
      <div>
        <h1>{greeting(new Date().getHours(), person.value?.name ?? '')}</h1>
        <Summary />
      </div>
      <div class="home-her">
        <HerMark size={64} />
        <span class={`her-word${her === 'unreachable' ? ' unreachable' : ''}`}>{herWord.value}</span>
      </div>
    </header>
  );
}
