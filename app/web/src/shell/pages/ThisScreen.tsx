// This screen: the motion switch and the way out.
import { useState } from 'preact/hooks';
import { signOut } from '../../session/session';
import { motion, toggleMotion } from '../motion';

export function ThisScreen() {
  const [failed, setFailed] = useState(false);
  const leave = () => signOut().then(() => setFailed(false), () => setFailed(true));
  return (
    <section class="page-screen" aria-labelledby="this-screen">
      <h2 class="label" id="this-screen">This screen</h2>
      <div class="page-screen-acts">
        <button class="btn sm" type="button" aria-pressed={motion.value === 'reduced'} onClick={toggleMotion}>
          {motion.value === 'reduced' ? 'Motion: reduced' : 'Motion: full'}
        </button>
        <button class="btn sm" type="button" onClick={() => void leave()}>Sign out</button>
      </div>
      {failed && <span class="meta" role="alert">Sign-out failed. Try again.</span>}
    </section>
  );
}
