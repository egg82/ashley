// The person's chats: the list, one chat and its conversations, a new chat, renaming and deleting one, and a message in one.
// A chat's thread is `chat:<id>`; the live feed names it when it got a turn.
import { answer, ApiError } from './client';
import type { ChatConversations, ChatDropped, CommandRefused, ChatList, ChatMessage, ChatReply, ChatSummary } from './types';

function sendJson(method: string, path: string, body: unknown): Promise<Response> {
  return fetch(path, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
}

/** A page of the person's chats, newest activity first; `project` `loose` keeps those on no bench, a bench's id those on it. */
export async function getChats(limit: number, project: string | null = null): Promise<ChatList> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (project !== null) query.set('project', project);
  return answer(await fetch(`/api/chats?${query}`), 200, 'GET /api/chats');
}

export async function getChatSummary(id: number): Promise<ChatSummary> {
  return answer(await fetch(`/api/chats/${id}`), 200, 'GET /api/chats/{id}');
}

/** A new loose chat with no conversation yet. */
export async function createChat(): Promise<ChatSummary> {
  return answer(await sendJson('POST', '/api/chats', {}), 201, 'POST /api/chats');
}

export async function renameChat(id: number, title: string): Promise<ChatSummary> {
  return answer(await sendJson('PATCH', `/api/chats/${id}`, { title }), 200, 'PATCH /api/chats/{id}');
}

export async function deleteChat(id: number): Promise<void> {
  const response = await fetch(`/api/chats/${id}`, { method: 'DELETE' });
  if (response.status !== 204) throw new ApiError(response.status, 'DELETE /api/chats/{id}');
}

/** A page of the chat's conversations with their turns, newest activity first, after the `before` a page returned. */
export async function getChatConversations(id: number, limit: number, before: string | null): Promise<ChatConversations> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (before !== null) query.set('before', before);
  return answer(await fetch(`/api/chats/${id}/conversations?${query}`), 200, 'GET /api/chats/{id}/conversations');
}

export async function sendInChat(id: number, body: ChatMessage): Promise<ChatReply> {
  return answer(await sendJson('POST', `/api/chats/${id}/messages`, body), 200, 'POST /api/chats/{id}/messages');
}

/** How a drop ended: kept (200), the bench's refusal (409), or the status the server answered with. */
export type Dropped = { status: 200; dropped: ChatDropped } | { status: 409; refused: CommandRefused } | { status: number };

/** Drops `file` into chat `id`: its bytes are the body, its name and the type the browser gave ride in headers (the name
 * percent-encoded). It is kept on the chat's bench (made now when there was none) and drawn under a turn of its own. */
export async function dropFile(id: number, file: File): Promise<Dropped> {
  const response = await fetch(`/api/chats/${id}/files`, {
    method: 'POST',
    headers: { 'content-type': 'application/octet-stream', 'x-file-name': encodeURIComponent(file.name), 'x-file-type': file.type },
    body: file,
  });
  if (response.status === 200) return { status: 200, dropped: (await response.json()) as ChatDropped };
  if (response.status === 409) return { status: 409, refused: (await response.json()) as CommandRefused };
  return { status: response.status };
}
