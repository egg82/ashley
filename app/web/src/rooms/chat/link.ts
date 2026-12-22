// A website or a video a person puts into a chat by hand (`POST /api/chats/{id}/links`): the server judges the address,
// keeps it on the chat's bench and draws it under a turn of its own.
import { ApiError } from '../../api/client';
import { linkInChat } from '../../api/chats';
import type { ChatLink } from '../../api/types';
import type { whyNot } from '../workshop/pieces/why';

export type LinkKind = ChatLink['kind'];

/** A start typed as seconds, `m:ss` or `h:mm:ss`, in seconds; empty is 0; null when it is none of those. */
export function parseStart(text: string): number | null {
  const t = text.trim();
  if (!t) return 0;
  const parts = t.split(':');
  if (parts.length > 3 || !parts.every((p) => /^\d+$/.test(p))) return null;
  const nums = parts.map(Number);
  if (nums.slice(1).some((n) => n > 59)) return null;
  return nums.reduce((total, n) => total * 60 + n, 0);
}

export type Added = { ok: true; piece: number | null } | { ok: false; why: Parameters<typeof whyNot>[0] };

/** Puts the link into chat `chat`. */
export async function addLink(chat: number, link: ChatLink): Promise<Added> {
  try {
    const got = await linkInChat(chat, link);
    if ('dropped' in got) return { ok: true, piece: got.dropped.piece_id };
    if ('refused' in got) return { ok: false, why: got.refused.reason ?? 'failed' };
    return { ok: false, why: got.status === 410 ? 'closed' : 'failed' };
  } catch (error) {
    return { ok: false, why: error instanceof ApiError ? 'failed' : 'unreachable' };
  }
}
