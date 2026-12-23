// Source code in a `<pre>`: plain at once, then coloured when the highlighter has loaded. `language` is a fence tag or
// a kind's `language`; null lets the highlighter judge the text. The highlighter is imported here, on first render, so
// it is a chunk of its own and the first paint never carries it. `mark` puts those lines in a `mark.code-mark`.
import { useEffect, useState } from 'preact/hooks';
import { escapeHtml, markLines, type LineRange } from '../rooms/workshop/model/lines';

export function CodeBlock({ code, language, class: cls, mark }: { code: string; language: string | null; class?: string; mark?: LineRange }) {
  const [html, setHtml] = useState<{ code: string; language: string | null; html: string } | null>(null);
  useEffect(() => {
    let live = true;
    import('./highlight.ts')
      .then((m) => m.highlightCode(code, language))
      .then((h) => { if (live && h !== null) setHtml({ code, language, html: h }); })
      .catch((e: unknown) => console.warn('highlight failed', e instanceof Error ? e.message : e));
    return () => { live = false; };
  }, [code, language]);
  const done = html !== null && html.code === code && html.language === language ? html.html : null;
  return (
    <pre class={cls}>
      {done === null && !mark ? <code>{code}</code>
        : <code class={done === null ? undefined : 'hljs'} dangerouslySetInnerHTML={{ __html: mark ? markLines(done ?? escapeHtml(code), mark) : done ?? '' }} />}
    </pre>
  );
}
