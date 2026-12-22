// Where the page sits, Desk first (`crumbFor`): each segment before the last links, the last names the page.
import type { Crumb as Segment } from '../rooms';

export function Crumb({ trail }: { trail: readonly Segment[] }) {
  return (
    <nav class="crumb" aria-label="Where you are">
      <ol>
        {trail.map((c, i) => {
          const last = i === trail.length - 1;
          return (
            <li key={`${i}:${c.label}`} aria-current={last ? 'page' : undefined}>
              {c.href !== null && !last ? <a href={c.href}>{c.label}</a> : <span>{c.label}</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
