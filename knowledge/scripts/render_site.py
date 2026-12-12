#!/usr/bin/env python3
'''
@file render_site.py
@author John S. Durham
@date 2026-12-10
@description Renders the self-contained HTML5 doctrine site (dashboard, category pages, manual pages with TOC and inline SVG diagrams, interactive ICS forms, redirects.tsv, and Tier-1 PDF archive tree) for Kiwix ZIM compilation.
@andMore License: GPL-3.0. Dependencies: jinja2, markdown, beautifulsoup4, tomllib/tomli (with stdlib fallbacks). Scrubs all external URL/CDN/font schemes from rendered HTML5 output.
'''

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

try:
    import markdown as md_lib
except ModuleNotFoundError:
    md_lib = None  # type: ignore[assignment]

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ModuleNotFoundError:
    Environment = None  # type: ignore[assignment]

try:
    from bs4 import BeautifulSoup
except ModuleNotFoundError:
    BeautifulSoup = None  # type: ignore[assignment]


EXTERNAL_URL_RE = re.compile(r"https?://[^\s<>\"']+|//cdn\.[^\s<>\"']+|fonts\.googleapis\.com[^\s<>\"']*", re.IGNORECASE)
SLUG_RE = re.compile(r"[^a-z0-9]+")

CURATED_DIAGRAMS: dict[str, tuple[str, str]] = {
    "ics-quick-ref": (
        "diagrams/ics-org.svg.inc",
        "NIMS / ICS Command Staff & General Staff Hierarchy (AUXCOMM under Logistics -> Service Branch -> COML)",
    ),
    "field-trauma-survival": (
        "diagrams/mgrs-grid.svg.inc",
        "MGRS Grid Coordinate Plotting (Read RIGHT then UP; 4/6/8-digit precision)",
    ),
}


def slugify(text: str) -> str:
    '''
    @brief Convert heading text into a lowercase URL/anchor slug.
    @param text Heading string.
    @return ASCII kebab-case slug.
    '''
    slug = SLUG_RE.sub("-", text.lower()).strip("-")
    return slug or "section"


def strip_external_urls(content: str) -> str:
    '''
    @brief Remove http/https, //cdn., and Google Fonts strings from rendered HTML5.
    @param content Rendered HTML string.
    @return Offline-sanitized HTML string.
    '''
    return EXTERNAL_URL_RE.sub("[offline-ref]", content)


def fallback_markdown_to_html(md_text: str) -> str:
    '''
    @brief Minimal stdlib Markdown renderer used when python-markdown is not installed.
    @param md_text Markdown source string.
    @return Rendered HTML fragment.
    '''
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    def inline_fmt(s: str) -> str:
        s = html.escape(s, quote=False)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
        return s

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith("<figure") or stripped.startswith("<svg"):
            out.append(stripped)
            i += 1
            continue

        if stripped == "---":
            out.append("<hr>")
            i += 1
            continue

        # Headings
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline_fmt(m.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            bq: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq.append(inline_fmt(lines[i].strip().lstrip(">").strip()))
                i += 1
            out.append("<blockquote><p>" + "<br>".join(bq) + "</p></blockquote>")
            continue

        # Tables
        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows_html: list[str] = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows_html.append("<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in cells) + "</tr>")
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{inline_fmt(h)}</th>" for h in headers) + "</tr></thead>"
            tbody = "<tbody>" + "".join(rows_html) + "</tbody>"
            out.append(f"<table>{thead}{tbody}</table>")
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append("<li>" + inline_fmt(re.sub(r"^\s*[-*]\s+", "", lines[i])) + "</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append("<li>" + inline_fmt(re.sub(r"^\s*\d+\.\s+", "", lines[i])) + "</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph
        para: list[str] = []
        while (
            i < n
            and lines[i].strip()
            and not re.match(r"^(#{1,6}\s+|[-*]\s+|\d+\.\s+|>|---)", lines[i].strip())
        ):
            para.append(inline_fmt(lines[i].strip()))
            i += 1
        out.append("<p>" + " ".join(para) + "</p>")

    return "\n".join(out)


def markdown_to_html_with_toc(md_text: str) -> tuple[str, list[dict]]:
    if md_lib is not None:
        raw_html = md_lib.markdown(
            md_text,
            extensions=["tables", "fenced_code", "sane_lists"],
        )
    else:
        raw_html = fallback_markdown_to_html(md_text)

    toc: list[dict] = []
    seen_ids: dict[str, int] = {}

    if BeautifulSoup is not None:
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup.find_all(["h2", "h3"]):
            text = tag.get_text(" ", strip=True)
            base_id = slugify(text)
            count = seen_ids.get(base_id, 0) + 1
            seen_ids[base_id] = count
            hid = base_id if count == 1 else f"{base_id}-{count}"
            tag["id"] = hid
            toc.append({"level": int(tag.name[1]), "id": hid, "text": text})
        # Neutralize any external href/src attributes via BS4
        for a in soup.find_all("a", href=True):
            if EXTERNAL_URL_RE.search(a["href"]):
                a.unwrap()
        rendered = str(soup)
    else:
        def add_id(match: re.Match) -> str:
            lvl = int(match.group(1))
            inner = match.group(2)
            plain = re.sub(r"<[^>]+>", "", inner).strip()
            base_id = slugify(plain)
            count = seen_ids.get(base_id, 0) + 1
            seen_ids[base_id] = count
            hid = base_id if count == 1 else f"{base_id}-{count}"
            toc.append({"level": lvl, "id": hid, "text": plain})
            return f'<h{lvl} id="{hid}">{inner}</h{lvl}>'

        rendered = re.sub(r"<h([23])>(.*?)</h\1>", add_id, raw_html, flags=re.DOTALL)

    return strip_external_urls(rendered), toc


class SiteRenderer:
    '''
    @brief HTML5 page renderer backed by Jinja2 templates with a stdlib fallback.
    '''

    def __init__(self, templates_dir: Path) -> None:
        self.templates_dir = templates_dir
        if Environment is not None:
            self.env = Environment(
                loader=FileSystemLoader(str(templates_dir)),
                autoescape=select_autoescape(["html", "xml"]),
            )
        else:
            self.env = None

    def render_page(self, template_name: str, ctx: dict) -> str:
        if self.env is not None:
            tpl = self.env.get_template(template_name)
            return strip_external_urls(tpl.render(**ctx))
        return strip_external_urls(self._fallback_render(template_name, ctx))

    def _render_shell(self, ctx: dict, main_html: str) -> str:
        rp = ctx["root_prefix"]
        nav_cats = "\n".join(
            f'<a class="nav-link" href="{rp}categories/{c["id"]}.html">{html.escape(c["short_title"])}</a>'
            for c in ctx["categories"]
        )
        webp_src = (
            f'<source srcset="{rp}static/img/ordnance-knowledge-logo.webp" type="image/webp">'
            if ctx.get("has_logo_webp")
            else ""
        )
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(ctx["page_title"])} — {html.escape(ctx["site_title"])}</title>
  <link rel="icon" type="image/png" sizes="48x48" href="{rp}icons/favicon-48.png">
  <link rel="icon" type="image/png" sizes="32x32" href="{rp}static/icons/favicon-32.png">
  <link rel="apple-touch-icon" sizes="180x180" href="{rp}static/icons/apple-touch-icon.png">
  <link rel="stylesheet" href="{rp}static/css/ordnance.css">
</head>
<body>
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="{rp}index.html" aria-label="Ordnance Knowledge Dashboard">
        <picture>{webp_src}<img class="brand-logo" src="{rp}static/img/ordnance-knowledge-logo.png" srcset="{rp}static/img/ordnance-knowledge-logo.png 1x, {rp}static/img/ordnance-knowledge-logo@2x.png 2x" height="44" alt="Ordnance Knowledge"></picture>
        <span class="brand-sub">TIER-0 AIR-GAPPED DOCTRINE · v{html.escape(ctx["version"])}</span>
      </a>
      <nav class="nav-links" aria-label="Primary Navigation">
        <a class="nav-link" href="{rp}index.html">Dashboard</a>
        <a class="nav-link" href="{rp}ics-forms.html">ICS Forms</a>
        {nav_cats}
        <button id="toggle-redlight" class="btn btn-primary" type="button" aria-pressed="false">Mode: Tactical Dark</button>
      </nav>
    </div>
  </header>
  <main class="container">
    <div class="status-strip">
      <span><strong>OFFLINE DOCTRINE ARCHIVE</strong> — 100% Air-Gapped · Public Domain (17 U.S.C. § 105) · Zero External Assets</span>
      <span><span class="badge">OPSEC</span> Keep unit callsigns &amp; filled forms in <code>/data/ordnance-local/</code></span>
    </div>
    {main_html}
  </main>
  <footer class="site-footer">
    OrdnanceOS Offline Knowledge Base ({html.escape(ctx["version"])}) · Baked Tier-0 RootFS Doctrine Core · Full-Text Indexed via Xapian / Kiwix
  </footer>
  <script src="{rp}static/js/ics-forms.js" defer></script>
<script>document.querySelectorAll("a[data-tier1-pdf]").forEach(function(a){{a.setAttribute("href", a.getAttribute("data-tier1-pdf"));}});</script>
</body>
</html>
"""

    def _fallback_render(self, template_name: str, ctx: dict) -> str:
        if template_name == "ics_forms.html":
            raw = (self.templates_dir / "ics_forms.html").read_text(encoding="utf-8")
            m = re.search(r"\{%\s*block content\s*%\}(.*)\{%\s*endblock\s*%\}", raw, re.DOTALL)
            body = (m.group(1) if m else raw).replace("{{ root_prefix }}", ctx["root_prefix"])
            return self._render_shell(ctx, body)

        if template_name == "index.html":
            curated_html = []
            for card in ctx["curated_cards"]:
                curated_html.append(
                    f'<article class="card"><h2 class="card-title"><a href="manuals/{card["id"]}.html">'
                    f'{html.escape(card["title"])}</a><span class="badge">{html.escape(card["short_code"])}</span></h2>'
                    f'<p class="card-desc">{html.escape(card["summary"])}</p>'
                    f'<ul class="card-links"><li><a href="manuals/{card["id"]}.html">Open Quick-Reference Guide &rarr;</a></li></ul></article>'
                )
            cat_cards = []
            for cat in ctx["categories"]:
                doc_links = "".join(
                    f'<li><a href="manuals/{d["id"]}.html">{html.escape(d["short_code"])} — {html.escape(d["title"])}</a></li>'
                    for d in cat["docs"]
                )
                cat_cards.append(
                    f'<article class="card"><h3 class="card-title"><a href="categories/{cat["id"]}.html">'
                    f'{html.escape(cat["title"])}</a><span class="badge">{cat["doc_count"]} DOCS</span></h3>'
                    f'<p class="card-desc">{html.escape(cat["description"])}</p><ul class="card-links">{doc_links}</ul></article>'
                )
            webp_hero = (
                '<source srcset="static/img/ordnance-knowledge-logo.webp" type="image/webp">'
                if ctx.get("has_logo_webp")
                else ""
            )
            body = f"""<section>
              <div class="hero-brand">
                <picture>{webp_hero}<img class="brand-logo hero-logo" src="static/img/ordnance-knowledge-logo.png" srcset="static/img/ordnance-knowledge-logo.png 1x, static/img/ordnance-knowledge-logo@2x.png 2x" height="56" alt="Ordnance Knowledge"></picture>
                <div>
                  <h1 style="margin:0 0 0.25rem;">Field Doctrine &amp; Civil Defense Dashboard</h1>
                  <p class="card-desc">Immediate offline access to NIMS/ICS, AUXCOMM, DSCA / State Defense Force authorities, Tactical Signal &amp; HF/CW charts, Land Navigation (MGRS), and Field Trauma / Survival doctrine.</p>
                </div>
              </div>
              <div class="grid">
                <article class="card">
                  <h2 class="card-title"><span>Interactive ICS Forms</span><span class="badge">FILLABLE</span></h2>
                  <p class="card-desc">Offline fillable ICS 201, ICS 205 (Radio Comms Plan), ICS 205A, ICS 213 (General Message), ICS 214 (Activity Log), and ICS 309 (Comms Log) with JSON export &amp; print layout.</p>
                  <ul class="card-links">
                    <li><a href="ics-forms.html#ics-205">Open ICS 205 — Incident Radio Communications Plan</a></li>
                    <li><a href="ics-forms.html#ics-213">Open ICS 213 — General Message</a></li>
                    <li><a href="ics-forms.html#ics-214">Open ICS 214 — Activity Log</a> &middot; <a href="ics-forms.html#ics-309">ICS 309 — Comms Log</a></li>
                  </ul>
                </article>
                {"".join(curated_html)}
              </div>
            </section>
            <section>
              <h2>Doctrine Categories &amp; Reference Corpus</h2>
              <div class="grid">{"".join(cat_cards)}</div>
            </section>"""
            return self._render_shell(ctx, body)

        if template_name == "category.html":
            rp = ctx["root_prefix"]
            cards = []
            for doc in ctx["docs"]:
                pdf_li = (
                    f'<li><a href="#tier1-pdf" data-tier1-pdf="{doc["pdf_href"]}">Original Government PDF (Tier-1 Field Pack)</a></li>'
                    if doc.get("pdf_href")
                    else ""
                )
                cards.append(
                    f'<article class="card"><h2 class="card-title"><a href="{rp}manuals/{doc["id"]}.html">'
                    f'{html.escape(doc["title"])}</a><span class="badge">{html.escape(doc["short_code"])}</span></h2>'
                    f'<p class="card-desc">{html.escape(doc["summary"])}</p>'
                    f'<ul class="card-links"><li><a href="{rp}manuals/{doc["id"]}.html">Read HTML5 Document &rarr;</a></li>{pdf_li}</ul></article>'
                )
            body = (
                f'<p><a href="{rp}index.html">&larr; Back to Dashboard</a></p>'
                f'<h1>{html.escape(ctx["category"]["title"])}</h1>'
                f'<p class="card-desc">{html.escape(ctx["category"]["description"])}</p>'
                f'<div class="grid">{"".join(cards)}</div>'
            )
            return self._render_shell(ctx, body)

        if template_name == "manual.html":
            rp = ctx["root_prefix"]
            doc = ctx["doc"]
            toc_html = (
                '<ul class="toc-list">'
                + "".join(
                    f'<li class="toc-h{t["level"]}"><a href="#{t["id"]}">{html.escape(t["text"])}</a></li>'
                    for t in ctx["toc_items"]
                )
                + "</ul>"
                if ctx["toc_items"]
                else '<p class="card-desc">Single-section field reference.</p>'
            )
            rel_html = ""
            if ctx.get("related_pdfs"):
                rel_items = "".join(
                    f'<li><a href="#tier1-pdf" data-tier1-pdf="{p["href"]}">{html.escape(p["short_code"])} (PDF)</a></li>'
                    for p in ctx["related_pdfs"]
                )
                rel_html = f'<hr><h2>Tier-1 Archival PDFs</h2><ul class="toc-list">{rel_items}</ul>'
            diag_html = ""
            if ctx.get("diagram_svg"):
                diag_html = (
                    f'<figure class="diagram-frame">{ctx["diagram_svg"]}'
                    f'<figcaption class="card-desc">{html.escape(ctx["diagram_caption"])}</figcaption></figure>'
                )
            pdf_box = ""
            if doc.get("pdf_href"):
                pdf_box = (
                    f'<div class="pdf-crosslink-box"><div><strong>Original Government PDF Archive (Tier-1 Field Pack)</strong><br>'
                    f'<span class="card-desc">Requires <code>ordnance-doctrine-pdfs.zim</code> mounted in <code>/data/kiwix/field/</code>.</span></div>'
                    f'<a class="btn btn-primary" href="#tier1-pdf" data-tier1-pdf="{doc["pdf_href"]}">Open Original PDF ({html.escape(doc["pdf_filename"])})</a></div>'
                )
            body = f"""<p><a href="{rp}index.html">&larr; Dashboard</a> &middot;
              <a href="{rp}categories/{doc["category"]}.html">{html.escape(ctx["category_title"])}</a></p>
              <div class="reader-layout">
                <aside class="toc-sidebar" aria-label="Table of Contents">
                  <h2>Contents</h2>
                  <p><span class="badge">{html.escape(doc["short_code"])}</span></p>
                  {toc_html}{rel_html}
                </aside>
                <article class="article-body">
                  <div class="status-strip">
                    <span><strong>{html.escape(doc["short_code"])}</strong> · {html.escape(doc["agency"])} ({html.escape(doc["publication_date"])})</span>
                    <span>{html.escape(doc["public_domain_basis"])}</span>
                  </div>
                  {diag_html}
                  {ctx["body_html"]}
                  {pdf_box}
                </article>
              </div>"""
            return self._render_shell(ctx, body)

        raise ValueError(f"Unknown template: {template_name}")


def build_pdfs_zim_tree(manifest: dict, cache_dir: Path, html_pdfs_dir: Path, static_dir: Path) -> int:
    if html_pdfs_dir.exists():
        shutil.rmtree(html_pdfs_dir)
    pdfs_out = html_pdfs_dir / "pdfs"
    pdfs_out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(static_dir, html_pdfs_dir / "static", dirs_exist_ok=True)
    if (static_dir / "icons").is_dir():
        shutil.copytree(static_dir / "icons", html_pdfs_dir / "icons", dirs_exist_ok=True)

    rows: list[str] = []
    copied = 0
    for src in manifest.get("sources", []):
        if not src.get("include_in_pdfs", True):
            continue
        cached = cache_dir / src["filename"]
        if cached.exists():
            shutil.copy2(cached, pdfs_out / src["filename"])
            size_kb = cached.stat().st_size // 1024
            rows.append(
                f'<tr><td><code>{html.escape(src["short_code"])}</code></td>'
                f'<td><a href="pdfs/{html.escape(src["filename"])}">{html.escape(src["title"])}</a></td>'
                f'<td>{html.escape(src["agency"])}</td><td>{size_kb} KB</td></tr>'
            )
            copied += 1

    meta = manifest["metadata"]
    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Tier-1 Archival PDFs — {html.escape(meta["title"])}</title>
  <link rel="icon" type="image/png" href="static/icons/favicon-48.png">
  <link rel="stylesheet" href="static/css/ordnance.css">
</head>
<body>
  <main class="container">
    <h1>OrdnanceOS Tier-1 Archival Government PDFs</h1>
    <p class="card-desc">Unaltered public-domain government manuals cross-linked from <code>ordnance-doctrine-core.zim</code>.</p>
    <table>
      <thead><tr><th>Code</th><th>Manual PDF</th><th>Agency</th><th>Size</th></tr></thead>
      <tbody>{"".join(rows) if rows else '<tr><td colspan="4">No PDFs cached in this build (run make fetch build-pdfs).</td></tr>'}</tbody>
    </table>
  </main>
<script>document.querySelectorAll("a[data-tier1-pdf]").forEach(function(a){{a.setAttribute("href", a.getAttribute("data-tier1-pdf"));}});</script>
</body>
</html>
"""
    (html_pdfs_dir / "index.html").write_text(strip_external_urls(index_html), encoding="utf-8")
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description="Render OrdnanceOS Knowledge Base HTML5 site & redirects.tsv")
    parser.add_argument("--manifest", type=Path, default=Path("manifest.toml"))
    parser.add_argument("--ingested-dir", type=Path, default=Path("build/ingested"))
    parser.add_argument("--html-core-dir", type=Path, default=Path("build/html_core"))
    parser.add_argument("--html-pdfs-dir", type=Path, default=Path("build/html_pdfs"))
    parser.add_argument("--cache-dir", type=Path, default=Path("build/cache/pdfs"))
    parser.add_argument("--offline-curated-only", action="store_true")
    args = parser.parse_args()

    knowledge_root = args.manifest.resolve().parent
    templates_dir = knowledge_root / "templates"
    static_dir = knowledge_root / "static"

    with args.manifest.open("rb") as f:
        manifest = tomllib.load(f)

    meta = manifest["metadata"]
    tier1_base = meta.get("tier1_pdfs_base", "/ordnance-doctrine-pdfs/A/pdfs").rstrip("/")
    source_by_id = {s["id"]: s for s in manifest.get("sources", [])}

    if args.html_core_dir.exists():
        shutil.rmtree(args.html_core_dir)
    (args.html_core_dir / "manuals").mkdir(parents=True, exist_ok=True)
    (args.html_core_dir / "categories").mkdir(parents=True, exist_ok=True)
    shutil.copytree(static_dir, args.html_core_dir / "static", dirs_exist_ok=True)
    if (static_dir / "icons").is_dir():
        shutil.copytree(static_dir / "icons", args.html_core_dir / "icons", dirs_exist_ok=True)

    renderer = SiteRenderer(templates_dir)

    # Assemble all documents (curated first, then ingested PDFs)
    docs: list[dict] = []
    curated_cards: list[dict] = []

    for c in manifest.get("curated", []):
        md_file = knowledge_root / c["source_file"]
        if not md_file.exists():
            print(f"[render] ERROR: Missing curated card {md_file}", file=sys.stderr)
            return 1
        related_pdfs = []
        for pid in c.get("related_pdfs", []):
            if pid in source_by_id:
                s = source_by_id[pid]
                related_pdfs.append(
                    {
                        "id": pid,
                        "short_code": s["short_code"],
                        "href": f"{tier1_base}/{s['filename']}",
                    }
                )
        doc_rec = {
            "id": c["id"],
            "title": c["title"],
            "short_code": c["short_code"],
            "category": c["category"],
            "summary": c["summary"],
            "agency": "OrdnanceOS Curated Doctrine",
            "publication_date": meta["version"],
            "public_domain_basis": "Public-Domain Doctrine Synthesis (CC0 / 17 U.S.C. § 105)",
            "markdown_text": md_file.read_text(encoding="utf-8"),
            "related_pdfs": related_pdfs,
            "pdf_href": "",
            "pdf_filename": "",
            "is_curated": True,
        }
        docs.append(doc_rec)
        curated_cards.append(doc_rec)

    ingested_index = args.ingested_dir / "index.json"
    if not args.offline_curated_only and ingested_index.exists():
        for entry in json.loads(ingested_index.read_text(encoding="utf-8")):
            md_path = Path(entry["markdown_file"])
            if not md_path.exists():
                continue
            assets_src = Path(entry["assets_dir"])
            if assets_src.exists() and any(assets_src.iterdir()):
                assets_dst = args.html_core_dir / "static" / "extracted" / entry["id"]
                shutil.copytree(assets_src, assets_dst, dirs_exist_ok=True)
            docs.append(
                {
                    "id": entry["id"],
                    "title": entry["title"],
                    "short_code": entry["short_code"],
                    "category": entry["category"],
                    "summary": f"{entry['agency']} ({entry['pages']} pages extracted to full-text HTML5).",
                    "agency": entry["agency"],
                    "publication_date": entry.get("publication_date", ""),
                    "public_domain_basis": entry.get("public_domain_basis", "U.S. Government Public Domain"),
                    "markdown_text": md_path.read_text(encoding="utf-8"),
                    "related_pdfs": [],
                    "pdf_href": f"{tier1_base}/{entry['pdf_filename']}",
                    "pdf_filename": entry["pdf_filename"],
                    "is_curated": False,
                }
            )

    # Also register public-domain catalog stub cards for unfetched manuals so operators
    # can see the full Tier-1 PDF cross-link reference & search metadata offline.
    ingested_ids = {d["id"] for d in docs}
    for s in manifest.get("sources", []):
        if s["id"] in ingested_ids:
            continue
        stub_md = (
            f"# {s['title']}\n\n"
            f"**Document Code:** `{s['short_code']}` · **Agency:** {s['agency']} · **Published:** {s.get('publication_date', '')}\n\n"
            f"> **Tier-1 Full Manual Reference:** This reference entry links to the unaltered public-domain PDF in "
            f"`ordnance-doctrine-pdfs.zim` when Tier 1 (`/data/kiwix/field/`) is mounted. "
            f"Run `make -C knowledge fetch build-core` with network access to embed full extracted HTML5 chapters directly inside Tier 0.\n\n"
            f"## Authority & Provenance\n\n"
            f"- **Basis:** {s.get('public_domain_basis', 'U.S. Federal Government Work')}\n"
            f"- **Archive Filename:** `{s['filename']}`\n"
            f"- **Category:** `{s['category']}`\n"
        )
        docs.append(
            {
                "id": s["id"],
                "title": s["title"],
                "short_code": s["short_code"],
                "category": s["category"],
                "summary": f"{s['agency']} — Public-domain manual reference (Tier-1 PDF cross-linked).",
                "agency": s["agency"],
                "publication_date": s.get("publication_date", ""),
                "public_domain_basis": s.get("public_domain_basis", "U.S. Federal Government Work"),
                "markdown_text": stub_md,
                "related_pdfs": [],
                "pdf_href": f"{tier1_base}/{s['filename']}",
                "pdf_filename": s["filename"],
                "is_curated": False,
            }
        )

    # Categories ordered by manifest order
    categories_raw = manifest.get("categories", {})
    categories: list[dict] = []
    for cat_id, cinfo in sorted(categories_raw.items(), key=lambda kv: kv[1].get("order", 99)):
        cat_docs = [d for d in docs if d["category"] == cat_id]
        categories.append(
            {
                "id": cat_id,
                "title": cinfo["title"],
                "short_title": cinfo["short_title"],
                "description": cinfo["description"],
                "docs": cat_docs,
                "doc_count": len(cat_docs),
            }
        )
    cat_title_map = {c["id"]: c["title"] for c in categories}

    base_ctx = {
        "site_title": meta["title"],
        "version": meta["version"],
        "categories": categories,
        "has_logo_webp": (static_dir / "img" / "ordnance-knowledge-logo.webp").is_file(),
    }

    # 1. Dashboard index.html
    index_html = renderer.render_page(
        "index.html",
        {**base_ctx, "page_title": "Dashboard", "root_prefix": "", "curated_cards": curated_cards},
    )
    (args.html_core_dir / "index.html").write_text(index_html, encoding="utf-8")

    # 2. Interactive ICS Forms workspace
    ics_html = renderer.render_page(
        "ics_forms.html",
        {**base_ctx, "page_title": "Fillable ICS Forms (201/205/205A/213/214/309)", "root_prefix": ""},
    )
    (args.html_core_dir / "ics-forms.html").write_text(ics_html, encoding="utf-8")

    # 3. Category pages
    for cat in categories:
        cat_html = renderer.render_page(
            "category.html",
            {
                **base_ctx,
                "page_title": cat["title"],
                "root_prefix": "../",
                "category": cat,
                "docs": cat["docs"],
            },
        )
        (args.html_core_dir / "categories" / f"{cat['id']}.html").write_text(cat_html, encoding="utf-8")

    # 4. Manual pages
    for doc in docs:
        body_html, toc_items = markdown_to_html_with_toc(doc["markdown_text"])
        diagram_svg = ""
        diagram_caption = ""
        if doc["id"] in CURATED_DIAGRAMS:
            rel_svg, diagram_caption = CURATED_DIAGRAMS[doc["id"]]
            svg_path = templates_dir / rel_svg
            if svg_path.exists():
                diagram_svg = svg_path.read_text(encoding="utf-8")

        page_html = renderer.render_page(
            "manual.html",
            {
                **base_ctx,
                "page_title": f"{doc['short_code']} — {doc['title']}",
                "root_prefix": "../",
                "doc": doc,
                "category_title": cat_title_map.get(doc["category"], doc["category"]),
                "body_html": body_html,
                "toc_items": toc_items,
                "related_pdfs": doc["related_pdfs"],
                "diagram_svg": diagram_svg,
                "diagram_caption": diagram_caption,
            },
        )
        (args.html_core_dir / "manuals" / f"{doc['id']}.html").write_text(page_html, encoding="utf-8")

    # 5. redirects.tsv for zimwriterfs --redirects (exact 3-column TSV: url\ttitle\ttarget_url)
    redirects = [
        ("ics205", "ICS 205 Radio Communications Plan", "ics-forms.html"),
        ("ics213", "ICS 213 General Message", "ics-forms.html"),
        ("ics214", "ICS 214 Activity Log", "ics-forms.html"),
        ("ics309", "ICS 309 Communications Log", "ics-forms.html"),
        ("ics", "NIMS / ICS Quick Reference", "manuals/ics-quick-ref.html"),
        ("auxcomm", "AUXCOMM Field Operations Guide Checklist", "manuals/auxcomm-fog-checklist.html"),
        ("dsca", "DSCA & State Defense Force Reference", "manuals/dsca-state-guard.html"),
        ("hf", "HF / CW / EAM & Time Standard Charts", "manuals/hf-cw-eam-charts.html"),
        ("march", "Field Trauma MARCH & Survival Priorities", "manuals/field-trauma-survival.html"),
        ("mgrs", "MGRS Land Navigation Quick Reference", "manuals/field-trauma-survival.html"),
    ]
    redirects_path = args.html_core_dir.parent / "redirects.tsv"
    redirects_path.write_text(
        "\n".join("\t".join(r) for r in redirects) + "\n",
        encoding="utf-8",
    )

    # 6. Tier-1 PDFs ZIM staging tree
    pdf_count = build_pdfs_zim_tree(manifest, args.cache_dir, args.html_pdfs_dir, static_dir)

    print(
        f"[render] Complete: {len(docs)} manuals ({len(curated_cards)} curated), "
        f"{len(categories)} categories, ICS forms workspace, {len(redirects)} redirects, "
        f"{pdf_count} Tier-1 PDFs staged."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
