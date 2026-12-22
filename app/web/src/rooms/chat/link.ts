// A website or a video a person adds to a chat by hand: an `add` command on the chat's bench, its body shaped as
// `ashley.workshop.embed` reads it, carrying the person's latest turn in the chat so it is drawn under it. The server
// judges the address; this only shapes the body. It needs a bench the chat already has and a message of the person's in it.
import { applyCommand } from '../../api/client';
import type { CommandRefused } from '../../api/types';
import { firstLine } from '../her/attached';
import { unreachable } from '../workshop/model/benches';
import type { Talk } from './openChat';

export type LinkFormat = 'site' | 'video';

export function isLink(format: string): format is LinkFormat {
  return format === 'site' || format === 'video';
}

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

/** A site's address alone; a video's JSON object, with `start` only when it is not 0. */
export function linkBody(format: LinkFormat, address: string, start: number): string {
  const url = address.trim();
  if (format !== 'video') return url;
  return JSON.stringify(start > 0 ? { url, start } : { url });
}

/** The title typed, else the address's host, else `fallback`, cut to `max` characters. */
export function linkTitle(typed: string, address: string, fallback: string, max: number): string {
  let host = '';
  try {
    host = new URL(address.trim()).hostname;
  } catch {
    // An address the server will refuse still needs a title to be refused with.
  }
  return firstLine(typed.trim() || host || fallback, max);
}

/** The person's newest stored turn in the chat; null when there is none. */
export function turnFor(talks: readonly Talk[]): number | null {
  return talks.flatMap((t) => t.lines).filter((l) => l.author === 'person').reduce<number | null>((got, l) => l.turn ?? got, null);
}

export type Added = { ok: true; piece: number | null } | { ok: false; why: CommandRefused['reason'] | 'unreachable' | 'failed' };

/** Adds the piece to bench `bench` under turn `turn`. */
export async function addLink(bench: number, turn: number, piece: { kind: string; title: string; body: string }): Promise<Added> {
  try {
    const got = await applyCommand(bench, { type: 'add', ...piece }, turn);
    return 'reason' in got ? { ok: false, why: got.reason } : { ok: true, piece: got.piece_id };
  } catch (error) {
    return { ok: false, why: unreachable(error) ? 'unreachable' : 'failed' };
  }
}
