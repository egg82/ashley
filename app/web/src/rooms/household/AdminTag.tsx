// The dashed "admin" mark on what only an admin may change: a member sees the control hatched and disabled, never hidden.
export function AdminTag({ text = 'admin' }: { text?: string }) {
  return <span class="hh-adm" title="Only an admin can change this">{text}</span>;
}
