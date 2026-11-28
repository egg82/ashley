// The dashed "admin" mark on what only an admin may change; a member sees the control hatched and disabled, never hidden.
export function AdminTag() {
  return <span class="adm-tag" title="Only an admin can change this">admin</span>;
}
