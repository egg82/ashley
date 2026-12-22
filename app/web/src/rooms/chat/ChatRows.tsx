// Chats as rows, each opening its chat: title, last line, how many results, when, and the project's name where `project`
// gives one.
import type { ChatSummary } from '../../api/types';
import { Icon } from '../../shell/frame/Icon';
import { lastLine, rowMeta } from './chatRow';
import { chatPath } from './chats';

export function ChatRows({ rows, project }: { rows: readonly ChatSummary[]; project?: (chat: ChatSummary) => string | null }) {
  return (
    <ul class="pj-chats">
      {rows.map((c) => (
        <li key={c.id}>
          <a class="pj-chat" href={chatPath(c.id)}>
            <span class="pj-chat-ico"><Icon name="chat" /></span>
            <span class="pj-chat-text"><b>{c.title}</b>{c.last_line && <span class="pj-last">{lastLine(c)}</span>}<small class="meta">{[project?.(c), rowMeta(c)].filter(Boolean).join(' · ')}</small></span>
            <span class="pj-go" aria-hidden="true">→</span>
          </a>
        </li>
      ))}
    </ul>
  );
}
