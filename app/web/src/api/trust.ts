// What she may just do: the approvals of one scope, a connection's or (with none given) the signed-in person's own,
// read and replaced whole. A 409 means the choices changed since the revision sent; callers read `ApiError.status`.
import { answer } from './client';
import type { TrustRow, TrustSettings } from './types';

const pathOf = (connection: number | null) => (connection === null ? '/api/trust' : `/api/connections/${connection}/trust`);

export async function getTrust(connection: number | null): Promise<TrustSettings> {
  return answer(await fetch(pathOf(connection)), 200, `GET ${pathOf(connection)}`);
}

export async function putTrust(connection: number | null, revision: number, picks: { kind: string; value: TrustRow['value'] }[]): Promise<TrustSettings> {
  const response = await fetch(pathOf(connection), {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ revision, picks }),
  });
  return answer(response, 200, `PUT ${pathOf(connection)}`);
}
