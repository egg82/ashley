// A loose chat joining a project: filed into one the person picks, or its own bench made a project by naming it. Each answers
// null when it went through, or what to say when it did not (`voice.md`: what didn't happen, then what to do).
import { ApiError } from '../../api/client';
import { fileChat, makeProject } from '../../api/chats';
import type { ChatFileRefused, ChatSummary } from '../../api/types';
import { loadBenches } from '../workshop/model/benches';
import { loadChats } from './chats';
import { refresh, summary } from './openChat';

const SAYS: Record<string, string> = {
  in_project: 'This chat is already in a project.',
  full: "That project has no room for this chat's results. Nothing moved. Archive or remove something there first.",
};

/** What a refusal says in plain words. */
export function said(refused: ChatFileRefused): string {
  return SAYS[refused.reason ?? refused.code] ?? "That project couldn't take it. Nothing moved.";
}

async function landed(got: ChatSummary): Promise<void> {
  summary.value = got;
  void loadBenches();
  void loadChats();
  await refresh();
}

async function attempt(call: (chat: number) => Promise<ChatSummary | ChatFileRefused>): Promise<{ words: string } | ChatSummary> {
  const chat = summary.value?.id;
  if (chat === undefined) return { words: "Didn't move it. Try again." };
  try {
    const got = await call(chat);
    if ('code' in got) return { words: said(got) };
    await landed(got);
    return got;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return { words: "That project isn't there any more. Nothing moved." };
    return { words: "Can't reach Ashley. Nothing moved. Try again." };
  }
}

/** Files the open chat into project `project`; null when it was, else what to say. */
export async function moveTo(project: number): Promise<string | null> {
  const got = await attempt((chat) => fileChat(chat, project));
  return 'words' in got ? got.words : null;
}

/** Makes the open chat a project called `title`; its id when it is one, else what to say. */
export async function becomeProject(title: string): Promise<number | string> {
  const got = await attempt((chat) => makeProject(chat, title));
  return 'words' in got ? got.words : (got.bench_id ?? "Didn't make it a project. Try again.");
}
