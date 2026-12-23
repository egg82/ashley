"""An interactive piece's body (kind `interactive`, format `interactive`): one HTML page with its style and script
inline, run by the client in a sealed frame (`ashley.web.static`). It passes when its `style` and `script` elements are
closed and it holds something to show: an element besides the page's own scaffolding, or a script that is not blank.
Nothing is judged by the words in it. Its longest length is the kind's `max_chars`. An empty body is a draft and
passes.

It holds no `<link>` element: WebKit opens a connection for a `preconnect` link with no script, which the frame's policy
does not stop. Two parsers read for one, and either refuses: the standard library's tags, and the tree an HTML5 parser
builds with scripting on, as the frame runs, through template contents and `srcdoc` documents. Browsers differ on what
a `<select>` keeps, so one holds only `_IN_SELECT`, and on what follows a `<plaintext>`, so there is none."""

from html.parser import HTMLParser

from justhtml import Element, JustHTML, Node

_SCAFFOLD = frozenset({"html", "head", "body", "meta", "title", "style", "base", "script"})
_REFUSED = frozenset({"link", "plaintext"})
_IN_SELECT = frozenset({"option", "optgroup", "hr", "#text", "#comment"})
_AHEAD = "<!doctype html><script></script><style></style>"
"""What the frame puts before her page (`interactive-frame.html`), so hers is parsed from the same place."""


class _Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.shows = False
        self.linked = False
        self.open: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self.open = tag
        self.linked = self.linked or tag in _REFUSED
        self.shows = self.shows or tag not in _SCAFFOLD

    def handle_endtag(self, tag: str) -> None:
        if tag == self.open:
            self.open = None

    def handle_data(self, data: str) -> None:
        if self.open == "script" and data.strip():
            self.shows = True


def _holds_a_link(body: str) -> bool:
    """Whether the frame, or a `srcdoc` frame inside it, could make a `<link>` element of `body` with no script."""
    documents = [_AHEAD + body]
    while documents:
        nodes: list[tuple[Node, bool]] = [(JustHTML(documents.pop(), sanitize=False, scripting_enabled=True).root, False)]
        while nodes:
            node, selected = nodes.pop()
            if node.name in _REFUSED or (selected and node.name not in _IN_SELECT):
                return True
            if isinstance(node, Element) and node.name == "iframe" and (srcdoc := (node.attrs or {}).get("srcdoc")):
                documents.append(srcdoc)
            inside = selected or node.name == "select"
            nodes.extend((child, inside) for child in node.children or ())
            content = getattr(node, "template_content", None)
            if content is not None:
                nodes.append((content, inside))
    return False


def well_formed(body: str) -> bool:
    if not body.strip():
        return True
    page = _Page()
    page.feed(body)
    page.close()
    return page.shows and page.open is None and not page.linked and not _holds_a_link(body)
