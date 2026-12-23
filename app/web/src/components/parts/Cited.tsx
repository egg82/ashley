// The card of a conversation turn, a bench or a piece her reply cited: the record is read when the card is drawn, by the
// routes that check who is asking, and following it goes where Find's results go. `CitedView` is pure; `Cited` reads.
import { useEffect, useState } from 'preact/hooks';
import { citedPlace, nounOf, readCited, type CitedKind, type CitedPlace, type CitedRead } from './citedView';
import { Conversation } from './Find';
import type { CitedSource } from './sources';

export function CitedView({ read, place, opened, onFollow, retry }: {
  read: CitedRead | undefined; place: CitedPlace; opened: boolean; onFollow: () => void; retry: () => void;
}) {
  const noun = nounOf(place);
  if (read === undefined) return <p class="meta e-card">Reading…</p>;
  if (read === 'gone') return <p class="meta e-card">That {noun} is gone, or isn't yours to read.</p>;
  if (read === 'failed') {
    return (
      <p class="e-card e-down" role="alert">
        <span class="unk">couldn't read that {noun}</span>
        <button class="btn sm ghost" type="button" onClick={retry}>Try again</button>
      </p>
    );
  }
  return (
    <section class="k-fact k-cited" aria-label={read.what}>
      <h2 class="label">{read.what}</h2>
      <p class="k-fact-text k-cited-words"><bdi>{read.words}</bdi></p>
      <p class="meta">{read.from && <><bdi>{read.from}</bdi> · </>}{read.day}</p>
      <button class="btn sm ghost" type="button" aria-expanded={place.to === 'conversation' ? opened : undefined} onClick={onFollow}>
        {opened ? 'Close' : 'Open'} the {noun}
      </button>
    </section>
  );
}

export function Cited({ source, kind, citedRef }: { source: CitedSource; kind: CitedKind; citedRef: string }) {
  const [read, setRead] = useState<CitedRead | undefined>(undefined);
  const [opened, setOpened] = useState(false);
  const [tries, setTries] = useState(0);
  useEffect(() => {
    let current = true;
    const place = citedPlace(kind, citedRef);
    setRead(undefined);
    if (place) void readCited(source, place).then((got) => { if (current) setRead(got); });
    return () => { current = false; };
  }, [source, kind, citedRef, tries]);
  const place = citedPlace(kind, citedRef);
  if (!place) return null;
  const follow = () => (place.to === 'bench' ? source.openBench(place.bench, place.piece) : setOpened(!opened));
  return (
    <>
      <CitedView read={read} place={place} opened={opened} onFollow={follow} retry={() => setTries(tries + 1)} />
      {opened && place.to === 'conversation' && <Conversation source={source} id={place.conversation} turn={place.turn} />}
    </>
  );
}
