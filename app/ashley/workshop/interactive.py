"""An interactive piece's body (kind `interactive`, format `interactive`): one HTML page with its style and script
inline, run by the client in a sealed frame (`ashley.web.static`). It passes when its `style` and `script` elements are
closed and it holds something to show: an element besides the page's own scaffolding, or a script that is not blank.
Nothing is judged by the words in it. Its longest length is the kind's `max_chars`. An empty body is a draft and
passes."""

from html.parser import HTMLParser

_SCAFFOLD = frozenset({"html", "head", "body", "meta", "title", "style", "link", "base", "script"})


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.shows = False
        self.open: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self.open = tag
        self.shows = self.shows or tag not in _SCAFFOLD

    def handle_endtag(self, tag: str) -> None:
        if tag == self.open:
            self.open = None

    def handle_data(self, data: str) -> None:
        if self.open == "script" and data.strip():
            self.shows = True


def well_formed(body: str) -> bool:
    if not body.strip():
        return True
    page = _Page()
    page.feed(body)
    page.close()
    return page.shows and page.open is None
