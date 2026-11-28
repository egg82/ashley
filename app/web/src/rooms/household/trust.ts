// The approvals of each scope as last read (a connection's, or the signed-in person's own), and what the last save came to.
// Unread stays unknown: there is no default row to show in its place.
import { signal, type Signal } from '@preact/signals';
import { ApiError } from '../../api/client';
import { getTrust, putTrust } from '../../api/trust';
import type { TrustRow, TrustSettings } from '../../api/types';
import { picksWith } from './trustChoices';

export type TrustLoad = 'loading' | 'ready' | 'failed';
export type TrustSaid = 'saved' | 'failed' | 'changed' | 'refused' | 'not_yours';

/** One scope's state: `connection` null is the person's own. `saving` is the kind being saved, null when none is. */
export type Scope = {
  connection: number | null;
  settings: Signal<TrustSettings | null>;
  state: Signal<TrustLoad>;
  saving: Signal<string | null>;
  said: Signal<TrustSaid | null>;
};

const scopes = new Map<number | null, Scope>();

export function scopeOf(connection: number | null): Scope {
  let found = scopes.get(connection);
  if (!found) {
    found = { connection, settings: signal(null), state: signal('loading'), saving: signal(null), said: signal(null) };
    scopes.set(connection, found);
  }
  return found;
}

export async function loadTrust(scope: Scope): Promise<void> {
  scope.state.value = 'loading';
  try {
    scope.settings.value = await getTrust(scope.connection);
    scope.state.value = 'ready';
  } catch {
    scope.settings.value = null;
    scope.state.value = 'failed';
  }
}

/** Saves one kind's choice; the others keep what was read. A stale revision reloads and says so. */
export async function setTrust(scope: Scope, kind: string, value: TrustRow['value']): Promise<void> {
  const now = scope.settings.value;
  if (!now || scope.saving.value) return;
  scope.saving.value = kind;
  scope.said.value = null;
  try {
    scope.settings.value = await putTrust(scope.connection, now.revision, picksWith(now.rows, kind, value));
    scope.said.value = 'saved';
  } catch (e) {
    const status = e instanceof ApiError ? e.status : 0;
    scope.said.value = status === 409 ? 'changed' : status === 422 ? 'refused' : status === 403 ? 'not_yours' : 'failed';
    if (status === 409) await loadTrust(scope);
  } finally {
    scope.saving.value = null;
  }
}
