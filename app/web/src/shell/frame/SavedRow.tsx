// One saved row: the picture, title and line (a press goes to where the newest version is drawn), Unsave, a ⋯ of what
// works away from an open chat, and the versions folded under it.
import { useLocation } from 'preact-iso';
import { useState } from 'preact/hooks';
import { refresh } from '../../rooms/chat/openChat';
import { act } from '../../rooms/chat/pieceActs';
import { Removal } from '../../rooms/chat/PieceMenu';
import { lineOf, openAt, pathTo } from '../../rooms/saved/row';
import { rereadKept, setSaved, type Kept } from '../../rooms/saved/saved';
import { SavedThumb } from '../../rooms/saved/SavedThumb';
import { refresh as refreshProject } from '../../rooms/workshop/model/bench';
import { Icon } from './Icon';
import { MoreMenu } from './MoreMenu';

interface Props {
  k: Kept;
  /** The row is in the open chat's panel, not on a project's page. */
  here: boolean;
  /** Shuts the phone sheet. */
  off: () => void;
}

function Options({ k, here, off, shut, unsave }: Props & { shut: () => void; unsave: () => void }) {
  const [asking, setAsking] = useState(false);
  const { offers, save, title } = k;
  const send = (type: 'archive' | 'restore' | 'remove', done: string) => {
    shut();
    off();
    setAsking(false);
    void act(save.bench_id, { type, piece_id: save.newest_id }, `${done} ${title}`,
      async () => { await Promise.all([rereadKept(), here ? refresh() : refreshProject()]); });
  };
  const item = (name: string, run: () => void) => <button class="btn sm ghost" type="button" onClick={run}>{name}</button>;
  return (
    <>
      {k.chat !== null && <a class="btn sm ghost" href={openAt(k)} onClick={() => { shut(); off(); }}>Open in its chat</a>}
      {item('Unsave', () => { shut(); unsave(); })}
      {offers.archive && item('Archive', () => send('archive', 'Archived'))}
      {offers.restore && item('Restore from the archive', () => send('restore', 'Restored'))}
      {offers.remove && <Removal asking={asking} ask={() => setAsking(true)} keep={() => setAsking(false)} remove={() => send('remove', 'Removed')} />}
      {offers.download && <a class="btn sm ghost" href={offers.download.url} download={offers.download.name} onClick={shut}>Download</a>}
    </>
  );
}

function Versions({ k, off }: Pick<Props, 'k' | 'off'>) {
  const { route } = useLocation();
  const [nowhere, setNowhere] = useState(false);
  const go = async (id: number) => {
    const from = location.pathname;
    setNowhere(false);
    const to = await pathTo(k, id);
    if (location.pathname !== from) return;
    // A project's own page is the answer when no chat draws the version; pressed there, it would do nothing.
    if (to === from) return setNowhere(true);
    off();
    route(to);
  };
  return (
    <details class="saved-versions">
      <summary>{k.versions.length} versions</summary>
      <ul>
        {k.versions.map((v) => {
          const said = (
            <>
              <b>{`v${v.number}`}</b>
              <span class="meta">{v.when}</span>
              {v.id === k.save.piece_id && v.id !== k.save.newest_id && <span class="meta">You saved this one</span>}
              {v.archived && <span class="meta">Archived</span>}
            </>
          );
          return (
            <li key={v.id}>
              {v.id === k.save.newest_id
                ? <a class="saved-version" href={openAt(k)} onClick={off}>{said}</a>
                : <button class="saved-version" type="button" onClick={() => void go(v.id)}>{said}</button>}
            </li>
          );
        })}
      </ul>
      {nowhere && <p class="meta" role="alert">Couldn’t find where that version is drawn.</p>}
    </details>
  );
}

export function SavedRow({ k, here, off, anchor }: Props & { anchor?: string }) {
  const unsave = async () => {
    if (await setSaved(k.save.bench_id, k.save.piece_id, false) && here) void refresh();
  };
  return (
    <li class="saved-row" id={anchor}>
      <a class="saved-open" href={openAt(k)} onClick={off}>
        <SavedThumb thumb={k.thumb} kind={k.of} />
        <b>{k.title}</b>
        <small>{lineOf(k.kind, k.number, k.versions.length)}</small>
      </a>
      <span class="saved-acts">
        <button class="btn sm ghost" type="button" aria-label={`Unsave ${k.title}`} title="Unsave" onClick={() => void unsave()}><Icon name="saved" /></button>
        <MoreMenu label={`Options for ${k.title}`}>
          {(shut) => <Options k={k} here={here} off={off} shut={shut} unsave={() => void unsave()} />}
        </MoreMenu>
      </span>
      {k.versions.length > 1 && <Versions k={k} off={off} />}
    </li>
  );
}
