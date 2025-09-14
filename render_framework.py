# universal_word_renderer.py
# -*- coding: utf-8 -*-
"""
Universal, extensible Word renderer

Features
- Class-based element renderers with registry + decorator
- Flow nodes (repeaters) driven by a separate `export` payload
- Scope stack so elements know all active parent flow objects
- Default renderers for common HTML elements
- Orchestrator that walks your template JSON (pages + flows) and renders to .docx

Requires:
    pip install python-docx bs4 lxml requests

Typical usage:
    from universal_word_renderer import SampleDocRenderer, _registry, RenderContext
    doc = SampleDocRenderer(_registry).render(TEMPLATE_JSON, export=EXPORT_JSON, ctx=RenderContext())
    doc.save("output.docx")
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

from bs4 import BeautifulSoup, Tag, NavigableString

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.table import Table as DocxTable

# ---------------------------------------------------------------------
# Matching primitives
# ---------------------------------------------------------------------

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


# ---------------------------------------------------------------------
# Renderer registry + decorator
# ---------------------------------------------------------------------

class RendererRegistry:
    def __init__(self):
        self._items: List[Tuple[MatchRule, Type["ElementRenderer"]]] = []

    def register(self, *, rule: MatchRule, renderer: Type["ElementRenderer"]) -> None:
        self._items.append((rule, renderer))
        self._items.sort(key=lambda it: it[0].priority, reverse=True)

    def resolve(self, node: Tag) -> Optional[Type["ElementRenderer"]]:
        for rule, renderer in self._items:
            if rule.matches(node):
                return renderer
        return None


_registry = RendererRegistry()


def renderer(
    *,
    tag: Optional[str] = None,
    css_class: Optional[str] = None,
    elem_id: Optional[str] = None,
    predicate: Optional[Callable[[Tag], bool]] = None,
    priority: int = 0,
):
    """Decorator to register an ElementRenderer for nodes matching the rule."""
    rule = MatchRule(tag=tag, css_class=css_class, elem_id=elem_id, predicate=predicate, priority=priority)

    def _wrap(cls: Type["ElementRenderer"]):
        _registry.register(rule=rule, renderer=cls)
        return cls

    return _wrap


# ---------------------------------------------------------------------
# RenderContext with scope/flow chain support
# ---------------------------------------------------------------------

DataSource = Callable[[Tag, "RenderContext"], Any]

@dataclass
class RenderContext:
    # arbitrary run-time variables (styles, helpers, user, locale, etc.)
    vars: Dict[str, Any] = field(default_factory=dict)
    # data lookups by logical model name
    data_sources: Dict[str, DataSource] = field(default_factory=dict)
    # global router if you prefer one function over per-model sources
    fetch_router: Optional[Callable[[str, Tag, "RenderContext"], Any]] = None

    # private: stack of active flow scopes (outer → inner)
    _flow_stack: List[Tuple[str, Any]] = field(default_factory=list)

    # ---- flow scope API ----
    def push_flow(self, model: str, obj: Any) -> None:
        self._flow_stack.append((model, obj))

    def pop_flow(self) -> None:
        if self._flow_stack:
            self._flow_stack.pop()

    def nearest(self, model: str) -> Any:
        """Return the nearest (innermost) object for a model from the flow stack."""
        for m, o in reversed(self._flow_stack):
            if m == model:
                return o
        return None

    def flow_chain(self) -> List[Tuple[str, Any]]:
        """Full chain from outer → inner."""
        return list(self._flow_stack)

    def current_scope_map(self) -> Dict[str, Any]:
        """
        Dict of the nearest object for each model name visible in scope.
        Innermost object for a duplicate model wins.
        """
        out: Dict[str, Any] = {}
        for m, o in self._flow_stack:
            out[m] = o
        return out

    # ---- data access ----
    def get_data(self, source_name: Optional[str], node: Tag) -> Any:
        if not source_name:
            return None
        # Prefer scope object if available
        scoped = self.nearest(source_name)
        if scoped is not None:
            return scoped
        # Otherwise try router or per-model data source functions
        if self.fetch_router:
            return self.fetch_router(source_name, node, self)
        fn = self.data_sources.get(source_name)
        if fn:
            return fn(node, self)
        raise KeyError(f"No data found or data source registered for '{source_name}'")


# ---------------------------------------------------------------------
# Base renderer
# ---------------------------------------------------------------------

class ElementRenderer:
    """
    Subclass for each HTML element.
    Override:
      - fetch(self, node, ctx) -> Any       # optional data retrieval
      - render(self, node, data, doc, ctx)  # must add output to doc
    """

    def fetch(self, node: Tag, ctx: RenderContext) -> Any:
        # 1) Explicit binding: data-model="Name"
        if (model := node.get("data-model")):
            return ctx.get_data(model, node)
        # 2) Generic: pass the current scope map so children can pick
        return ctx.current_scope_map()

    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        raise NotImplementedError("render() must be implemented")

    def render_children(self, node: Tag, doc: Document, ctx: RenderContext, engine: "HtmlEngine") -> None:
        for child in node.children:
            if isinstance(child, NavigableString):
                continue
            if isinstance(child, Tag):
                engine.render_node(child, doc, ctx)


# ---------------------------------------------------------------------
# Default concrete renderers
# ---------------------------------------------------------------------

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
        if node.get("data-bold") == "1":
            run.bold = True
        if node.get("data-ital") == "1":
            run.italic = True

@renderer(tag="div", priority=10)
class DivToParagraphRenderer(ElementRenderer):
    """Default 'div' → paragraph if only text; otherwise descend."""
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        only_text = all(isinstance(ch, NavigableString) for ch in node.children)
        text = node.get_text(strip=True)
        if text and only_text:
            doc.add_paragraph(text)
        else:
            self.render_children(node, doc, ctx, engine=ctx.vars["engine"])

@renderer(tag="img", priority=95)
class ImageRenderer(ElementRenderer):
    def fetch(self, node: Tag, ctx: RenderContext) -> Any:
        return {"src": node.get("src"), "width": node.get("width")}

    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        src = (data or {}).get("src")
        width_attr = (data or {}).get("width")
        if not src:
            return
        downloader: Optional[Callable[[str], str]] = ctx.vars.get("download_image_to_path")
        if downloader:
            local_path = downloader(src)
            if width_attr:
                # crude: px → inches assuming 96dpi
                doc.add_picture(local_path, width=Inches(float(width_attr) / 96.0))
            else:
                doc.add_picture(local_path)
        else:
            # Fallback: add as a text marker
            doc.add_paragraph(f"[image: {src}]")

@renderer(tag="table", priority=98)
class TableRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        rows: List[List[str]] = []
        tbody = node.find("tbody") or node
        for tr in tbody.find_all("r", recursive=False):
            # Typo guard: GrapesJS often uses <tr>; ensure correct name
            pass
        for tr in tbody.find_all("tr", recursive=False):
            cells = [cell.get_text(strip=True) for cell in tr.find_all(["td", "th"], recursive=False)]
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
        add_hyperlink = ctx.vars.get("add_hyperlink")
        if callable(add_hyperlink):
            add_hyperlink(p, href, text)
        else:
            p.add_run(f"{text} ({href})")

# Specialized examples (override generic behavior when you have known classes)

@renderer(tag="div", css_class="card-title", priority=110)
class CardTitleRenderer(ElementRenderer):
    def render(self, node: Tag, data: Any, doc: Document, ctx: RenderContext) -> None:
        p = doc.add_paragraph(style="Title")
        p.add_run(node.get_text(strip=True))


# ---------------------------------------------------------------------
# HTML engine
# ---------------------------------------------------------------------

class HtmlEngine:
    """
    Parses HTML and renders into a python-docx Document using registered element renderers.
    """
    def __init__(self, registry: RendererRegistry):
        self.registry = registry

    def render_html(self, html: str, doc: Document, ctx: RenderContext) -> None:
        soup = BeautifulSoup(html or "", "lxml")
        root = soup.body or soup
        ctx.vars["engine"] = self  # allow renderers to recurse via ctx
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
            # Fallback: emit text and descend
            text = node.get_text(strip=True)
            if text:
                doc.add_paragraph(text)
            for child in node.children:
                if isinstance(child, Tag):
                    self.render_node(child, doc, ctx)
            return
        renderer = renderer_cls()
        data = renderer.fetch(node, ctx)
        renderer.render(node, data, doc, ctx)


# ---------------------------------------------------------------------
# Orchestrator: template + export + flows
# ---------------------------------------------------------------------

class SampleDocRenderer:
    """
    Renders the JSON template format with support for flow loops driven by a separate `export` payload.

    Template JSON (schema excerpt):
        {
          "version": 1,
          "rootOrder": ["pg_1","fl_1", ...],
          "nodes": {
            "fl_1": {"type":"flow","model":"Untersuchungsbereich","children":[ ... ], ...},
            "pg_1": {"type":"page","name":"Page 1","html":"<body>...</body>", ...},
            ...
          }
        }

    Export JSON (separate object, NOT inside the template):
        {
          "Untersuchungsbereich": [ {...}, {...} ],
          "Bauteil": [ {...}, {...} ],
          ...
        }

    Behavior:
      - For each flow node with a model, looks up a list in export[model] (by default)
      - Repeats rendering of the flow's children for each item, pushing scope (model, item)
      - Descendants can access the entire chain via ctx.current_scope_map() / ctx.flow_chain()
    """

    def __init__(
        self,
        registry: RendererRegistry,
        *,
        flow_item_adapter: Optional[Callable[[str, RenderContext, Dict[str, List[Any]]], List[Any]]] = None
    ):
        self.engine = HtmlEngine(registry)
        self.flow_item_adapter = flow_item_adapter

    def render(
        self,
        doc_json: Dict[str, Any],
        *,
        export: Dict[str, List[Any]],
        ctx: Optional[RenderContext] = None
    ) -> Document:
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
                    document.add_heading(name, level=1)
                html = node.get("html", "")
                self.engine.render_html(html, document, ctx)
                document.add_page_break()
                return

            if typ == "flow":
                model = node.get("model")
                children = node.get("children", [])
                # Flow without a model → structural group: just descend once
                if not model:
                    for child in children:
                        walk(child)
                    return

                # Choose items from adapter (if provided) or export[model]
                if self.flow_item_adapter:
                    items = self.flow_item_adapter(model, ctx, export)
                else:
                    items = export.get(model, [])

                if not isinstance(items, list):
                    raise TypeError(f"export['{model}'] must be a list, got {type(items).__name__}")

                # Repeat children per item with scope
                for item in items:
                    ctx.push_flow(model, item)
                    try:
                        for child in children:
                            walk(child)
                    finally:
                        ctx.pop_flow()
                return

            # Unknown type: ignore
            return

        for root_id in order:
            walk(root_id)

        return document


# ---------------------------------------------------------------------
# Optional helpers: hyperlink + image downloader + example data wiring
# ---------------------------------------------------------------------

def default_add_hyperlink(paragraph, url: str, text: str):
    """
    Add a clickable hyperlink to a python-docx Paragraph.
    """
    part = paragraph.part
    r_id = part.relate_to(
        url,
        reltype="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0000FF")
    rPr.append(u); rPr.append(color)
    new_run.append(rPr)

    t = OxmlElement("w:t"); t.text = text
    new_run.append(t)

    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def make_context_with_defaults() -> RenderContext:
    """
    Returns a RenderContext preloaded with convenience helpers.
    - add_hyperlink: usable by AnchorRenderer
    - download_image_to_path: basic HTTP downloader (writes to temp file)
    Customize/replace for your environment (e.g., caching, auth, etc.).
    """
    import os
    import tempfile
    import requests

    ctx = RenderContext()

    ctx.vars["add_hyperlink"] = default_add_hyperlink

    def download_image_to_path(url: str) -> str:
        os.makedirs(tempfile.gettempdir(), exist_ok=True)
        suffix = "." + (url.split("?")[0].split("#")[0].split(".")[-1] or "img")
        fd, path = tempfile.mkstemp(prefix="uwr_img_", suffix=f".{suffix}")
        with requests.get(url, stream=True, timeout=10) as r:
            r.raise_for_status()
            with os.fdopen(fd, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        return path

    ctx.vars["download_image_to_path"] = download_image_to_path
    ctx.vars.setdefault("table_style", "Light Grid Accent 1")
    return ctx


# ---------------------------------------------------------------------
# Optional: flow item adapter for nested lists on the current parent
# ---------------------------------------------------------------------

def nested_list_first(model: str, ctx: RenderContext, export: Dict[str, List[Any]]) -> List[Any]:
    """
    If an object in the current scope (from outer→inner) has a list under key `model`,
    use that first; otherwise fall back to export[model].
    This enables patterns like:
        flow(Untersuchungsbereich) → each UB has UB["Bauteil"] list → flow(Bauteil) uses that nested list.
    """
    # Try from nearest dict in the scope chain that has a list under this model
    for _, obj in reversed(ctx.flow_chain()):
        if isinstance(obj, dict):
            val = obj.get(model)
            if isinstance(val, list):
                return val
    return export.get(model, [])


# ---------------------------------------------------------------------
# Example: specialized renderer that reads both UB and Bauteil from scope
# ---------------------------------------------------------------------

@renderer(tag="p", css_class="ub-bt-line", priority=200)
class UbBtLine(ElementRenderer):
    def render(self, node: Tag, data: Dict[str, Any], doc: Document, ctx: RenderContext) -> None:
        ub = data.get("Untersuchungsbereich")
        bt = data.get("Bauteil")
        parts = []
        if isinstance(ub, dict):
            parts.append(f"UB: {ub.get('title', ub.get('id', ''))}")
        if isinstance(bt, dict):
            parts.append(f"Bauteil: {bt.get('name', bt.get('id', ''))}")
        doc.add_paragraph(" | ".join(parts) if parts else "(no context)")


# ---------------------------------------------------------------------
# __all__
# ---------------------------------------------------------------------

__all__ = [
    # registry & decorator
    "_registry", "renderer", "RendererRegistry", "MatchRule",
    # context
    "RenderContext",
    # engine & orchestrator
    "HtmlEngine", "SampleDocRenderer",
    # helpers
    "make_context_with_defaults", "nested_list_first", "default_add_hyperlink",
    # base class for custom renderers
    "ElementRenderer",
]
