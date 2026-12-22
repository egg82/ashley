// The person's chats: the list, one chat and its conversations, a new chat, renaming and deleting one, and a message in one.
// A chat's thread is `chat:<id>`; the live feed names it when it got a turn.
import { answer, ApiError } from './client';
import type { ChatConversations, ChatDropped, ChatFileRefused, ChatLink, ChatLinkRefused, CommandRefused, ChatList, ChatMessage, ChatReply, ChatSummary } from './types';

function sendJson(method: string, path: string, body: unknown): Promise<Response> {
  return fetch(path, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
}

/** A page of the person's chats, newest activity first, after the `before` a page returned; `project` `loose` keeps those on no bench, a bench's id those on it. */
export async function getChats(limit: number, project: string | null = null, before: string | null = null): Promise<ChatList> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (project !== null) query.set('project', project);
  if (before !== null) query.set('before', before);
  return answer(await fetch(`/api/chats?${query}`), 200, 'GET /api/chats');
}

export async function getChatSummary(id: number): Promise<ChatSummary> {
  return answer(await fetch(`/api/chats/${id}`), 200, 'GET /api/chats/{id}');
}

/** A new chat with no conversation yet: loose, or working on `project`'s bench. */
export async function createChat(project: number | null = null): Promise<ChatSummary> {
  return answer(await sendJson('POST', '/api/chats', project === null ? {} : { project }), 201, 'POST /api/chats');
}

async function filing(response: Response, route: string): Promise<ChatSummary | ChatFileRefused> {
  if (response.status === 409) return (await response.json()) as ChatFileRefused;
  return answer(response, 200, route);
}

/** The chat conversation `id` of the person's is in: a new loose one when it was in none, after which the stream no longer
 * carries that conversation on. */
export async function continueAsChat(id: number): Promise<ChatSummary> {
  return answer(await fetch(`/api/chat/conversations/${id}/chat`, { method: 'POST' }), 200, 'POST /api/chat/conversations/{id}/chat');
}

/** Files loose chat `id` into open project `project`. A refusal (409) is an answer: nothing changed, and `code` and `reason` say why. */
export async function fileChat(id: number, project: number): Promise<ChatSummary | ChatFileRefused> {
  return filing(await sendJson('POST', `/api/chats/${id}/file`, { project }), 'POST /api/chats/{id}/file');
}

/** Makes loose chat `id` a project called `title`; a chat already in one is refused (409). */
export async function makeProject(id: number, title: string): Promise<ChatSummary | ChatFileRefused> {
  return filing(await sendJson('POST', `/api/chats/${id}/project`, { title }), 'POST /api/chats/{id}/project');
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

/** How a link ended: kept (200), refused by the bench (409) or for its address (422), or the status the server answered
 * with. */
export type Linked = { status: 200; dropped: ChatDropped } | { status: 409 | 422; refused: CommandRefused | ChatLinkRefused } | { status: number };

/** Puts a website or video into chat `id`: kept on the chat's bench (made now when there was none) and drawn under a turn
 * of its own. */
export async function linkInChat(id: number, body: ChatLink): Promise<Linked> {
  const response = await sendJson('POST', `/api/chats/${id}/links`, body);
  if (response.status === 200) return { status: 200, dropped: (await response.json()) as ChatDropped };
  if (response.status === 409 || response.status === 422) {
    return { status: response.status, refused: (await response.json()) as CommandRefused | ChatLinkRefused };
  }
  return { status: response.status };
}
