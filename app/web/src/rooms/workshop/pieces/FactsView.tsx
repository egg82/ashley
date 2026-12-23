// A facts piece read as a table: each value with its unit and where it came from. A `guessed` row is hatched, as
// an unknown is elsewhere, so what still needs measuring stands out.
// A choice row (`kind: "choice"`, what kind of thing something is) shows its label and its value in words.
// A body that is not the shape is shown as the text it is. Edited as JSON in the ordinary editor.
import { named, rowsOf, SOURCES } from './factRows';

export function FactsView({ body }: { body: string }) {
  const rows = rowsOf(body);
  if (!rows) return <div class="pbody plain"><p>{body}</p></div>;
  if (!rows.length) return <div class="pbody"><span class="meta">No facts yet.</span></div>;
  return (
    <div class="pbody meas">
      <table>
        <thead><tr><th>Name</th><th class="num">Value</th><th>Source</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name}>
              <th scope="row" title={r.name}>{named(r)}</th>
              {r.unit === undefined ? <td class="num words"><span class="meas-words">{r.value}</span></td> : (
                <td class="num">
                  {r.value}
                  {r.tolerance ? <span class="meta"> ±{r.tolerance}</span> : null} <span class="meta">{r.unit}</span>
                </td>
              )}
              <td>
                <span class="meas-src" data-source={SOURCES.includes(r.source) ? r.source : 'guessed'}>{r.source}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {rows.some((r) => r.ref) && (
        <ul class="meas-refs">
          {rows.filter((r) => r.ref).map((r) => <li key={r.name}><b>{named(r)}</b> <span class="meta">{r.ref}</span></li>)}
        </ul>
      )}
    </div>
  );
}
