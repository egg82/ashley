// A project page's drop target and its Add a file button: the files go to a new chat in the project, which opens
// (`her/desk/useDrops.ts`). A closed project takes nothing: it has no button, and a drop says why.
import { useState } from 'preact/hooks';
import { Attach } from '../her/desk/Attach';
import { useDrops } from '../her/desk/useDrops';
import { whyNot } from '../workshop/pieces/why';

/** `handlers` for the page's root, `over` while files are held above an open project, `add` its button, and `why` what a
 * drop on a closed one was told. */
export function useProjectDrops(id: number, closed: boolean) {
  const [turnedAway, setTurnedAway] = useState(false);
  const thread = `project:${id}`;
  const drops = useDrops(thread, null, closed ? async () => setTurnedAway(true) : undefined, id);
  return {
    handlers: drops.handlers,
    over: drops.over && !closed,
    add: closed ? null : <Attach label="Add a file" disabled={false} from={thread} onFiles={(files) => void drops.files(files)} />,
    why: closed && turnedAway ? whyNot('closed') : null,
  };
}
