// A person's own approvals: what she checks with them first, for what she does on her own that goes through no service
// (her reminders). What goes through a connection is asked first on that connection's card in Connections.
import { AsksFirst } from './AsksFirst';

export function TrustPanel() {
  return (
    <section class="panel hh-trustp" aria-labelledby="hh-trust-h">
      <div class="ph"><h3 id="hh-trust-h">Asks you first</h3></div>
      <div class="dc-body">
        <p class="meta">What she checks with you first when she acts on her own, for things that need no connected service.
          Anything you ask for she just does. What goes through a connection is set on its card in Connections.</p>
        <AsksFirst connection={null} />
      </div>
    </section>
  );
}
