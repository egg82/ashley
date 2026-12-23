// Needs you, under Settings: what waits on a person here, each with the room that holds its action.
import { facts } from './facts';
import { pickArea } from './pick';
import { herLine, type Need, needsYou, unread } from './needs';

function NeedRow({ n }: { n: Need }) {
  return (
    <li class="b-row">
      <div class="b-top">
        <div class="b-t">
          <span class="b-title">{n.title}</span>
          <div class="meta b-sub">{n.sub}</div>
        </div>
        <div class="b-acts"><a class="btn sm ghost" href={n.path} onClick={pickArea}>{n.act}</a></div>
      </div>
    </li>
  );
}

export function NeedsRoom() {
  const rows = needsYou(facts.value);
  return (
    <div class="set sf-needsroom">
      <div class="set-head"><h1>Needs you</h1></div>
      {unread(facts.value) && <p class="meta"><span class="unk">not read</span></p>}
      {rows && rows.length === 0 && <p class="meta">{herLine(rows)}</p>}
      {rows && rows.length > 0 && (
        <section class="b-lane" data-lane="waiting" aria-label="Needs you">
          <ul class="b-rows">{rows.map((n) => <NeedRow key={n.key} n={n} />)}</ul>
        </section>
      )}
      <p class="meta sf-foot">Last heard isn't recorded for any device yet, so none here claims to be online.</p>
    </div>
  );
}
