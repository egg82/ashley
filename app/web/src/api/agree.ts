// Answering a proposal by a tap (`POST /api/chat/agree`, `POST /api/chat/decline`), apart from `client.ts`, which
// `answer` and `ApiError` come from.
import { answer, ApiError } from './client';
import type { AgreeReply, AgreeRequest } from './types';

async function tapped(path: string, body: AgreeRequest): Promise<AgreeReply> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (response.status === 409) {
    const refused = (await response.json().catch(() => ({}))) as { code?: string };
    throw new ApiError(409, `POST ${path}`, refused.code);
  }
  return answer(response, 200, `POST ${path}`);
}

/** Agrees to the waiting proposal `body.proposal_id`: carries it out, no model asked; answers what became of each part. A
 * refusal (409) is an `ApiError` whose `code` is `gone`, `expired` or `not_yours`. Same-origin JSON. */
export function agreeTo(body: AgreeRequest): Promise<AgreeReply> {
  return tapped('/api/chat/agree', body);
}

/** Says no to that proposal: it is dropped, so it never runs or comes up again. Answers and refuses as `agreeTo` does. */
export function declineTo(body: AgreeRequest): Promise<AgreeReply> {
  return tapped('/api/chat/decline', body);
}
