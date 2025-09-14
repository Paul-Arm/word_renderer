# universal_word_renderer.py
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Type
from bs4 import BeautifulSoup, Tag, NavigableString
from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.table import _Cell as DocxCell, Table as DocxTable

# ---------- Matching primitives ----------

@dataclass(frozen=True)
class MatchRule:
    tag: Optional[str] = None
    css_class: Optional[str] = None
    elem_id: Optional[str] = None
    predicate: Optional[Callable[[Tag], bool]] = None
    priority: int = 0  # higher wins

    def matches(self, node: Tag) -> bool:
        if self.tag and node.name != self.tag:
            return False
        if self.css_class:
            classes = node.get("class", [])
            if self.css_class not in classes:
                return False
        if self.elem_id and node.get("id") != self.elem_id:
            return False
        if self.predicate and not self.predicate(node):
            return False
        return True


# ---------- Renderer registry ----------

class RendererRegistry:
    def __init__(self):
        # list of (rule, renderer_cls)
        self._items: List[Tuple[MatchRule, Type["ElementRenderer"]]] = []

    def register(self, *, rule: MatchRule, renderer: Type["ElementRenderer"]) -> None:
        self._items.append((rule, renderer))
        # keep highest priority first to speed selection
        self._items.sort(key=lambda it: it[0].priority, reverse=True)

    def resolve(self, node: Tag) -> Optional[Type["ElementRenderer"]]:
        for rule, renderer in self._items:
            if rule.matches(node):
                return renderer
        return None


# Decorator helpers
_registry = RendererRegistry()

def renderer(
    *,
    tag: Optional[str] = None,
    css_class: Optional[str] = None,
    elem_id: Optional[str] = None,
    predicate: Optional[Callable[[Tag], bool]] = None,
    priority: int = 0,
):
    rule = MatchRule(tag=tag, css_class=css_class, elem_id=elem_id, predicate=predicate, priority=priority)
    def _wrap(cls: Type["ElementRenderer"]):
        _registry.register(rule=rule, renderer=cls)
        return cls
    return _wrap


# ---------- Context & data access ----------

DataSource = Callable[[Tag, "RenderContext"], Any]

@dataclass
class RenderContext:
    # arbitrary per-run state (flow/page stacks, user, locale, etc.)
    vars: Dict[str, Any] = field(default_factory=dict)
    # map a logical "model" name to a callable for fetching data
    data_sources: Dict[str, DataSource] = field(default_factory=dict)
    # an optional global fetch(name, node, ctx) indirection
    fetch_router: Optional[Callable[[str, Tag, "RenderContext"], Any]] = None

    def get_data(self, source_name: Optional[str], node: Tag) -> Any:
        if not source_name:
            return None
        if self.fetch_router:
            return self.fetch_router(source_name, node, self)
        fn = self.data_sources.get(source_name)
        if not fn:
            raise KeyError(f"No data source registered under name '{source_name}'")
        return fn(node, self)


# ---------- Base renderer ----------

class ElementRenderer:
    """
    Subclass for each HTML element.
    Override:
      - fetch(self, node, ctx) -> Any       # optional data retrieval
      - render(self, node, data, doc, ctx)  # must add output to doc and/or return children handling instruction
    """
    def fetch(self, node: Tag, ctx: RenderContext) -> Any:
        # default: fetch from data-source hinted via data-model="name"
        model = node.get("data-model")
        return ctx.get_data(model, node) if model else None

    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        raise NotImplementedError("render() must be implemented")

    # helper: render all element children (tags) recursively
    def render_children(self, node: Tag, doc: Document, ctx: RenderContext, engine: "HtmlEngine") -> None:
        for child in node.children:
            if isinstance(child, NavigableString):
                # plain text nodes are handled by parent renderers, generally
                continue
            if isinstance(child, Tag):
                engine.render_node(child, doc, ctx)


# ---------- Default concrete renderers ----------

@renderer(tag="h1", priority=100)
class H1Renderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        p = doc.add_heading(level=1)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.runs[0].text = node.get_text(strip=True)

@renderer(tag="h2", priority=100)
class H2Renderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        p = doc.add_heading(level=2)
        p.runs[0].text = node.get_text(strip=True)

@renderer(tag="h3", priority=100)
class H3Renderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        p = doc.add_heading(level=3)
        p.runs[0].text = node.get_text(strip=True)

@renderer(tag="p", priority=90)
class ParagraphRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        paragraph = doc.add_paragraph()
        run = paragraph.add_run(node.get_text())
        # example styling from attrs
        if node.get("data-bold") == "1":
            run.bold = True
        if node.get("data-ital") == "1":
            run.italic = True

@renderer(tag="div", priority=10)
class DivToParagraphRenderer(ElementRenderer):
    """Default 'div' → paragraph with text; renders children if it has nested structure"""
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        # If div has only text -> one paragraph; else, descend
        text = node.get_text(strip=True)
        only_text = all(isinstance(ch, NavigableString) for ch in node.children)
        if text and only_text:
            doc.add_paragraph(text)
        else:
            self.render_children(node, doc, ctx, engine=ctx.vars["engine"])

@renderer(tag="img", priority=95)
class ImageRenderer(ElementRenderer):
    def fetch(self, node: Tag, ctx: RenderContext) -> Any:
        # return binary image content or local path; can be downloaded via requests
        src = node.get("src")
        return {"src": src}

    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        src = data["src"]
        width_attr = node.get("width")
        # NOTE: python-docx only inserts from a local file or file-like object.
        # In production, download to temp file. Here we support a hook:
        downloader: Optional[Callable[[str], str]] = ctx.vars.get("download_image_to_path")
        if downloader:
            local_path = downloader(src)
            if width_attr:
                doc.add_picture(local_path, width=Inches(float(width_attr) / 96.0))  # if width is CSS px
            else:
                doc.add_picture(local_path)
        else:
            # Fallback: emit the URL as caption text
            para = doc.add_paragraph()
            para.add_run(f"[image: {src}]")

@renderer(tag="table", priority=98)
class TableRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        # collect rows
        rows: List[List[str]] = []
        tbody = node.find("tbody") or node
        for tr in tbody.find_all("tr", recursive=False):
            cells = []
            for cell in tr.find_all(["td", "th"], recursive=False):
                cells.append(cell.get_text(strip=True))
            if cells:
                rows.append(cells)
        if not rows:
            return
        cols = max(len(r) for r in rows)
        table: DocxTable = doc.add_table(rows=len(rows), cols=cols)
        table.style = ctx.vars.get("table_style", "Light Grid Accent 1")
        for r_idx, row in enumerate(rows):
            for c_idx in range(cols):
                txt = row[c_idx] if c_idx < len(row) else ""
                cell = table.cell(r_idx, c_idx)
                cell.text = txt

@renderer(tag="a", priority=90)
class AnchorRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        href = node.get("href") or ""
        text = node.get_text(strip=True) or href
        p = doc.add_paragraph()
        run = p.add_run(text)
        # add hyperlink via low-level Oxml (python-docx doesn’t have a high-level API)
        # simplified approach: append URL in brackets if hyperlink creation is not wired
        if not ctx.vars.get("add_hyperlink"):
            p.add_run(f" ({href})")
        else:
            ctx.vars["add_hyperlink"](p, href, text)

# Example: specialized renderer by CSS class
@renderer(tag="div", css_class="card-title", priority=110)
class CardTitleRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        p = doc.add_paragraph(style="Title")
        p.add_run(node.get_text(strip=True))

# ---------- HTML engine ----------

class HtmlEngine:
    """
    Parses a snippet of HTML and renders into a python-docx Document using registered element renderers.
    """
    def __init__(self, registry: RendererRegistry):
        self.registry = registry

    def render_html(self, html: str, doc: Document, ctx: RenderContext) -> None:
        soup = BeautifulSoup(html, "lxml")
        # prefer <body> content if present
        root = soup.body or soup
        ctx.vars["engine"] = self  # allow children to recurse
        for node in root.children:
            if isinstance(node, NavigableString):
                text = str(node).strip()
                if text:
                    doc.add_paragraph(text)
                continue
            if isinstance(node, Tag):
                self.render_node(node, doc, ctx)

    def render_node(self, node: Tag, doc: Document, ctx: RenderContext) -> None:
        renderer_cls = self.registry.resolve(node)
        if renderer_cls is None:
            # fallback: paragraph with text and then descend
            text = node.get_text(strip=True)
            if text:
                doc.add_paragraph(text)
            # still render children to not lose structure
            for child in node.children:
                if isinstance(child, Tag):
                    self.render_node(child, doc, ctx)
            return
        renderer = renderer_cls()
        data = renderer.fetch(node, ctx)
        renderer.render(node, data, doc, ctx)


# ---------- Orchestrator for your SAMPLE_DOCUMENT ----------

class SampleDocRenderer:
    """
    Renders your JSON template format:
      - Respects rootOrder
      - For nodes with type 'page', processes their HTML
      - Flows are structural; if they have children, descend
    """
    def __init__(self, registry: RendererRegistry):
        self.engine = HtmlEngine(registry)

    def render(self, doc_json: Dict[str, Any], *, ctx: Optional[RenderContext] = None) -> Document:
        ctx = ctx or RenderContext()
        document = Document()
        ctx.vars.setdefault("table_style", "Light Grid Accent 1")

        nodes = doc_json["nodes"]
        order: List[str] = doc_json["rootOrder"]

        def walk(node_id: str):
            node = nodes[node_id]
            typ = node["type"]
            if typ == "page":
                name = node.get("name", "")
                if name:
                    # add a page heading
                    document.add_heading(name, level=1)
                html = node.get("html", "")
                self.engine.render_html(html, document, ctx)
                # hard page break after a page (except perhaps last; keep simple)
                document.add_page_break()
            elif typ == "flow":
                for child in node.get("children", []):
                    walk(child)
            else:
                # unknown: skip
                pass

        for root_id in order:
            walk(root_id)

        return document


# ---------- Example wiring for data sources (Django/ORM/API) ----------

def make_context_with_data_sources() -> RenderContext:
    ctx = RenderContext()

    # Example: attach a data source name used via data-model="Untersuchungsbereich"
    def ds_untersuchungsbereich(node: Tag, ctx: RenderContext):
        # In Django: MyModel.objects.filter(...).values(...)
        # Here we just return dummy data
        return {"title": "UB Title", "items": ["Alpha", "Beta", "Gamma"]}

    def ds_bauteil(node: Tag, ctx: RenderContext):
        return {"component": node.get("id") or "unknown", "status": "OK"}

    ctx.data_sources.update({
        "Untersuchungsbereich": ds_untersuchungsbereich,
        "Bauteil": ds_bauteil,
    })

    # Optional: image downloader hook (implement using requests + tempfile)
    def download_image_to_path(url: str) -> str:
        # ------- IMPLEMENT YOUR REAL DOWNLOADER HERE -------
        # For now, raise so you notice if you forgot to implement.
        raise RuntimeError("download_image_to_path() not implemented (provide local path)")
    ctx.vars["download_image_to_path"] = download_image_to_path

    # Optional: hyperlink injector using low-level Oxml
    def add_hyperlink(paragraph, url: str, text: str):
        # credit: common python-docx pattern for hyperlinks
        part = paragraph.part
        r_id = part.relate_to(url, reltype="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
        hyperlink = OxmlElement('w:hyperlink')
        hyperlink.set(qn('r:id'), r_id)  # qn helper defined below
        new_run = OxmlElement('w:r')
        rPr = OxmlElement('w:rPr')
        u = OxmlElement('w:u'); u.set(qn('w:val'), 'single')
        color = OxmlElement('w:color'); color.set(qn('w:val'), '0000FF')
        rPr.append(u); rPr.append(color)
        new_run.append(rPr)
        t = OxmlElement('w:t'); t.text = text
        new_run.append(t)
        hyperlink.append(new_run)
        paragraph._p.append(hyperlink)

    # helper for QName
    from docx.oxml.ns import qn
    ctx.vars["add_hyperlink"] = add_hyperlink
    ctx.vars["qn"] = qn
    return ctx
