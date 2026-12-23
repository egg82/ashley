// An automation piece's body read as Home Assistant's own config: its name and description, then When (triggers), Only
// if (conditions) and Then (actions) as sentences (`automationWords.ts`), each entity's id small beside them, and the JSON
// itself folded under it. A body that is not an object is shown as the text it is. Edited as JSON in the ordinary editor.
import { automationWords, type Line, parsedConfig } from './automationWords';

export function Lines({ list }: { list: Line[] }) {
  return (
    <ul>
      {list.map((line, i) => (
        <li key={i}>
          {line.says}
          {line.ids.length > 0 && <span class="meta auto-id">{line.ids.join(', ')}</span>}
          {line.sub && <Lines list={line.sub} />}
        </li>
      ))}
    </ul>
  );
}

function Section({ label, list }: { label: string; list: Line[] }) {
  if (!list.length) return null;
  return (
    <div class="auto-sec">
      <span class="meta">{label}</span>
      <Lines list={list} />
    </div>
  );
}

export function AutomationView({ body, title }: { body: string; title: string }) {
  const config = parsedConfig(body);
  if (!config) return <div class="pbody plain"><p>{body}</p></div>;
  const { triggers, conditions, actions } = automationWords(config);
  const alias = typeof config.alias === 'string' ? config.alias.trim() : '';
  const mode = typeof config.mode === 'string' ? config.mode : null;
  return (
    <div class="pbody auto">
      {(alias !== title.trim() || mode) && (
        <p class="auto-name">{alias ? alias !== title.trim() && alias : <span class="meta">No name yet</span>}
          {mode && <span class="pill">{mode}</span>}</p>
      )}
      {typeof config.description === 'string' && config.description && <p class="auto-desc">{config.description}</p>}
      {triggers.length ? <Section label="When" list={triggers} /> : <p class="meta">No trigger yet</p>}
      <Section label="Only if" list={conditions} />
      {actions.length ? <Section label="Then" list={actions} /> : <p class="meta">No action yet</p>}
      <details class="pfold"><summary class="meta">JSON</summary><pre><code>{JSON.stringify(config, null, 2)}</code></pre></details>
    </div>
  );
}
