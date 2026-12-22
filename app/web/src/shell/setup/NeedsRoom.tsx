// Needs you, under Settings: her line and what waits on a person here, each with the room that holds its action.
import { person } from '../../session/session';
import { facts } from './facts';
import { herLine, type Need, needsYou } from './needs';

function NeedRow({ n }: { n: Need }) {
  return (
    <li class="b-row">
      <div class="b-top">
        <div class="b-t">
          <span class="b-title">{n.title}</span>
          <div class="meta b-sub">{n.sub}</div>
        </div>
        <div class="b-acts"><a class="btn sm ghost" href={n.path}>{n.act}</a></div>
      </div>
    </li>
  );
}

export function NeedsRoom() {
  const rows = needsYou(facts.value);
  const line = herLine(rows);
  return (
    <div class="set sf-needsroom">
      <div class="set-head"><h1>Needs you</h1></div>
      {!line && <p class="meta">{person.value?.admin ? <span class="unk">not read</span> : 'Only an admin can see what is waiting here.'}</p>}
      {rows && rows.length > 0 && (
        <section class="b-lane" data-lane="waiting" aria-label="Needs you">
          <ul class="b-rows">{rows.map((n) => <NeedRow key={n.key} n={n} />)}</ul>
        </section>
      )}
      <p class="meta sf-foot">Last heard isn't recorded for any device yet, so none here claims to be online.</p>
    </div>
  );
}
