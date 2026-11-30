// The answers she offered to her own question, as buttons: a tap sends that label as the person's message, an ordinary
// turn she answers. The tapped one stays pressed and the rest wait, so one tap answers once.
import { useState } from 'preact/hooks';

export function Choices({ labels, answer }: { labels: readonly string[]; answer: (words: string) => void }) {
  const [tapped, setTapped] = useState<string | null>(null);
  return (
    <span class="fact-options choices" role="group" aria-label="Answers">
      {labels.map((l) => (
        <button key={l} type="button" class="fact-option" aria-pressed={l === tapped} disabled={tapped !== null}
          onClick={() => { setTapped(l); answer(l); }}>{l}</button>
      ))}
    </span>
  );
}
