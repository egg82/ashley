// Who is home, from the glance. Unknown renders as unknown: no names when presence cannot tell.
import type { HouseAway } from '../../api/types';
import type { HomeSource } from './sources';

/** The names, or "unknown" when presence cannot say, or "Nobody home"; `away` are drawn after them, dimmed, each with
 * the zone they are in or just "away". */
export function HomeNames({ names, away }: { names: readonly string[] | null | undefined; away?: readonly HouseAway[] | null }) {
  if (names == null) return <span class="unk">unknown</span>;
  const gone = away ?? [];
  if (!names.length && !gone.length) return <span class="k-none">Nobody home</span>;
  return (
    <span class="k-people">
      {names.map((n) => (
        <span key={n} class="pill k-person"><span class="who sm" aria-hidden="true">{n.slice(0, 1)}</span>{n}</span>
      ))}
      {gone.map((a) => (
        <span key={a.name} class="pill k-person k-out">
          <span class="who sm" aria-hidden="true">{a.name.slice(0, 1)}</span>{a.name}<span class="k-where">{a.place ?? 'away'}</span>
        </span>
      ))}
    </span>
  );
}

/** The home piece of a laid-out screen. */
export function Home({ source }: { source: HomeSource }) {
  return (
    <section class="k-home" aria-label="Who is home">
      <h2 class="label">Who is home</h2>
      <HomeNames names={source.home.value} away={source.away?.value} />
    </section>
  );
}
