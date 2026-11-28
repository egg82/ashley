// A web page's card, for a search result her reply cited: its site as a link to the page. The `ref` is the address a
// search of her turn returned; one that is not an http(s) address draws nothing.

/** The address `ref` names and its site, or null when it is not an http(s) address. */
export function webOf(ref: string | undefined): { url: string; site: string } | null {
  try {
    const parsed = new URL(ref ?? '');
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? { url: parsed.href, site: parsed.hostname } : null;
  } catch {
    return null;
  }
}

export function Web({ url }: { url: string | undefined }) {
  const page = webOf(url);
  if (!page) return null;
  return (
    <section class="k-fact k-web" aria-label="A web page">
      <h2 class="label">From the web</h2>
      <p class="k-fact-text"><a href={page.url} target="_blank" rel="noopener noreferrer">{page.site}</a></p>
    </section>
  );
}
