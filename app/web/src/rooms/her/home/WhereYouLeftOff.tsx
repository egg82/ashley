// "Pick up where you left off": the three newest chats as cards, each with how many results it made and when it last moved,
// linking to its page, with a link to all of them. Draws nothing while there are none, so Home has no gap where it goes.
import { rowMeta } from '../../chat/chatRow';
import { chatPath, chats } from '../../chat/chats';

const SHOWN = 3;

export function WhereYouLeftOff() {
  const newest = chats.value.slice(0, SHOWN);
  if (!newest.length) return null;
  return (
    <section class="home-left" aria-labelledby="home-left-h">
      <div class="home-lane-head">
        <h2 id="home-left-h">Where you left off</h2>
        <a class="link" href="/chat">All chats {'\u2192'}</a>
      </div>
      <ul class="home-left-cards">
        {newest.map((c) => (
          <li key={c.id}>
            <a class="home-left-card" href={chatPath(c.id)}>
              <b>{c.title}</b>
              <span class="meta">{rowMeta(c)}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
