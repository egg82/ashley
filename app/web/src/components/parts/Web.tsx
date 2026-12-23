// A web page's card, for a search result her reply cited: its title and address. The `ref` and `title` are what a search
// of her turn returned, written by strangers, so they are only ever text. With `link`, an https address is a link, opened
// in a new tab with no referrer; without it, as on a shared screen, nothing leads out. One that is not an http(s) address
// draws nothing.

/** The address `ref` names and its site, or null when it is not an http(s) address. */
export function webOf(ref: string | undefined): { url: string; site: string } | null {
  try {
    const parsed = new URL(ref ?? '');
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? { url: parsed.href, site: parsed.hostname } : null;
  } catch {
    return null;
  }
}

export function Web({ url, title, link }: { url: string | undefined; title?: string | null; link?: boolean }) {
  const page = webOf(url);
  if (!page) return null;
  return (
    <section class="k-fact k-web" aria-label="A web page">
      <h2 class="label">From the web</h2>
      {title && <p class="k-fact-text"><bdi>{title}</bdi></p>}
      <p class="meta k-web-at">{link && page.url.startsWith('https:')
        ? <a href={page.url} target="_blank" rel="noopener noreferrer">{page.url}</a>
        : page.url}</p>
    </section>
  );
}
