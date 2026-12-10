#!/usr/bin/env python3
'''
@file ingest_pdfs.py
@author John S. Durham
@date 2026-12-10
@description Extracts text, font-size-detected headings, tables, and diagrams from cached government PDFs into Xapian-indexable Markdown for ordnance-doctrine-core.zim.
@andMore License: GPL-3.0. Dependencies: PyMuPDF (pymupdf/fitz), tomllib/tomli. Strips http/https strings during ingestion so zero external URLs leak into Tier-0 HTML5 output.
'''

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


# Matches external HTTP/HTTPS URLs so extracted PDF text stays air-gapped.
URL_RE = re.compile(r"https?://[^\s<>()\"']+", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"[ \t]+")


def sanitize_text(text: str) -> str:
    '''
    @brief Strip external URL schemes and NUL bytes so zero http/https leaks enter html_core.
    @param text Raw text extracted from a PDF span or table cell.
    @return Offline-sanitized text string.
    '''
    text = URL_RE.sub("[external-ref-removed-offline]", text)
    text = text.replace("\x00", "")
    return text


def format_table_markdown(rows: list[list[str | None]]) -> str:
    '''
    @brief Convert a PyMuPDF 2D cell matrix into a Markdown table.
    @param rows Extracted table rows containing cell strings or None.
    @return Rendered Markdown table, or empty string if no non-empty rows exist.
    '''
    cleaned: list[list[str]] = []
    for row in rows:
        cells = [
            sanitize_text(WHITESPACE_RE.sub(" ", (c or "").replace("\n", " ").strip())).replace("|", "\\|")
            for c in row
        ]
        if any(cells):
            cleaned.append(cells)
    if not cleaned:
        return ""
    width = max(len(r) for r in cleaned)
    normalized = [r + [""] * (width - len(r)) for r in cleaned]
    header = "| " + " | ".join(normalized[0]) + " |"
    sep = "| " + " | ".join(["---"] * width) + " |"
    body = ["| " + " | ".join(r) + " |" for r in normalized[1:]]
    return "\n".join([header, sep, *body])


def _import_pymupdf():
    '''
    @brief Import PyMuPDF via the canonical pymupdf module name to silence FutureWarning.
    @return Imported PyMuPDF module object.
    '''
    try:
        import pymupdf as fitz  # type: ignore[import-not-found]
    except ImportError:
        import fitz  # type: ignore[import-not-found,no-redef]
    return fitz


def extract_pdf_to_markdown(pdf_path: Path, src_meta: dict, out_dir: Path, max_diagrams: int = 24) -> dict:
    '''
    @brief Convert a single cached PDF into Markdown text, tables, and extracted PNG diagrams.
    @param pdf_path Path to the source PDF file.
    @param src_meta Manifest metadata table for this manual.
    @param out_dir Output directory for generated Markdown and diagram PNGs.
    @param max_diagrams Maximum embedded raster figures extracted per manual.
    @return Dictionary containing ingestion metadata (page count, diagram count, output paths).
    '''
    fitz = _import_pymupdf()

    doc_id = src_meta["id"]
    assets_dir = out_dir / doc_id / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    md_parts: list[str] = [
        f"# {sanitize_text(src_meta['title'])}",
        "",
        f"**Document Code:** `{src_meta['short_code']}` · **Agency:** {src_meta['agency']} · "
        f"**Published:** {src_meta.get('publication_date', 'N/A')}",
        "",
        f"*{src_meta.get('public_domain_basis', 'U.S. Federal Government Public Domain Work')}*",
        "",
    ]

    extracted_diagrams = 0
    seen_xrefs: set[int] = set()

    with fitz.open(pdf_path) as pdf:
        page_count = len(pdf)
        toc = pdf.get_toc()
        if toc:
            md_parts.append("## Document Outline")
            md_parts.append("")
            for level, title, page_num in toc[:80]:
                indent = "  " * max(0, min(level - 1, 3))
                clean_title = sanitize_text(title.strip())
                if clean_title:
                    md_parts.append(f"{indent}- {clean_title} (p. {page_num})")
            md_parts.append("")

        for page_idx, page in enumerate(pdf, start=1):
            md_parts.append(f"## Page {page_idx}")
            md_parts.append("")

            # Structured text blocks with heading detection based on relative font size
            text_dict = page.get_text("dict")
            spans_sizes = [
                span.get("size", 10.0)
                for block in text_dict.get("blocks", [])
                if block.get("type") == 0
                for line in block.get("lines", [])
                for span in line.get("spans", [])
                if span.get("text", "").strip()
            ]
            median_size = sorted(spans_sizes)[len(spans_sizes) // 2] if spans_sizes else 10.0

            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                lines_text: list[str] = []
                max_span_size = 0.0
                for line in block.get("lines", []):
                    line_buf = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                    for span in line.get("spans", []):
                        if span.get("text", "").strip():
                            max_span_size = max(max_span_size, float(span.get("size", 0.0)))
                    if line_buf:
                        lines_text.append(line_buf)
                if not lines_text:
                    continue
                paragraph = sanitize_text(WHITESPACE_RE.sub(" ", " ".join(lines_text)).strip())
                if not paragraph:
                    continue
                if max_span_size >= median_size * 1.25 and len(paragraph) <= 140:
                    md_parts.append(f"### {paragraph}")
                else:
                    md_parts.append(paragraph)
                md_parts.append("")

            # Extract tables if PyMuPDF supports find_tables()
            if hasattr(page, "find_tables"):
                try:
                    tables = page.find_tables()
                    for t_idx, tbl in enumerate(tables.tables, start=1):
                        raw_rows = tbl.extract()
                        if raw_rows and len(raw_rows) >= 2:
                            md_table = format_table_markdown(raw_rows)
                            if md_table:
                                md_parts.append(f"#### Table (Page {page_idx}.{t_idx})")
                                md_parts.append("")
                                md_parts.append(md_table)
                                md_parts.append("")
                except Exception:
                    pass

            # Extract meaningful embedded diagrams/figures
            if extracted_diagrams < max_diagrams:
                for img_info in page.get_images(full=True):
                    if extracted_diagrams >= max_diagrams:
                        break
                    xref = img_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        pix = fitz.Pixmap(pdf, xref)
                        if pix.width < 120 or pix.height < 120:
                            continue
                        if pix.n - pix.alpha >= 4:
                            pix = fitz.Pixmap(fitz.csRGB, pix)
                        extracted_diagrams += 1
                        img_name = f"fig_p{page_idx}_{extracted_diagrams:02d}.png"
                        pix.save(assets_dir / img_name)
                        alt = html.escape(f"{src_meta['short_code']} Page {page_idx} Diagram {extracted_diagrams}")
                        md_parts.append(
                            f'<figure class="diagram-frame">'
                            f'<img src="../static/extracted/{doc_id}/{img_name}" alt="{alt}" loading="lazy">'
                            f"<figcaption>{alt}</figcaption></figure>"
                        )
                        md_parts.append("")
                    except Exception:
                        continue

    md_path = out_dir / f"{doc_id}.md"
    md_path.write_text("\n".join(md_parts), encoding="utf-8")
    meta_out = {
        "id": doc_id,
        "title": src_meta["title"],
        "short_code": src_meta["short_code"],
        "category": src_meta["category"],
        "agency": src_meta["agency"],
        "publication_date": src_meta.get("publication_date", ""),
        "public_domain_basis": src_meta.get("public_domain_basis", ""),
        "pdf_filename": src_meta["filename"],
        "markdown_file": str(md_path),
        "assets_dir": str(assets_dir),
        "pages": page_count,
        "diagrams": extracted_diagrams,
    }
    (out_dir / f"{doc_id}.meta.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    return meta_out


def main() -> int:
    '''
    @brief CLI entrypoint for batch PDF-to-Markdown ingestion.
    @return Process exit code (0 on success).
    '''
    parser = argparse.ArgumentParser(description="Ingest cached government PDFs into Markdown + diagrams")
    parser.add_argument("--manifest", type=Path, default=Path("manifest.toml"))
    parser.add_argument("--cache-dir", type=Path, default=Path("build/cache/pdfs"))
    parser.add_argument("--out-dir", type=Path, default=Path("build/ingested"))
    parser.add_argument("--offline-curated-only", action="store_true")
    args = parser.parse_args()

    with args.manifest.open("rb") as f:
        manifest = tomllib.load(f)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    index: list[dict] = []

    if args.offline_curated_only:
        print("[ingest] --offline-curated-only enabled: skipping PDF ingestion.")
        (args.out_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
        return 0

    sources = [s for s in manifest.get("sources", []) if s.get("include_in_core", True)]
    cached_sources = [s for s in sources if (args.cache_dir / s["filename"]).exists()]

    if cached_sources:
        try:
            _import_pymupdf()
        except ModuleNotFoundError:
            print(
                "[ingest] ERROR: Cached PDFs found but PyMuPDF (fitz) is not installed. "
                "Install knowledge/requirements.txt or run with --offline-curated-only.",
                file=sys.stderr,
            )
            return 1

    for src in cached_sources:
        pdf_path = args.cache_dir / src["filename"]
        print(f"[ingest] Extracting {src['id']} ({pdf_path.name})...")
        try:
            meta = extract_pdf_to_markdown(pdf_path, src, args.out_dir)
            index.append(meta)
            print(f"[ingest] OK {src['id']}: {meta['pages']} pages, {meta['diagrams']} diagrams")
        except Exception as exc:
            print(f"[ingest] WARN: Failed to ingest {src['id']}: {exc}", file=sys.stderr)

    (args.out_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"[ingest] Complete: {len(index)} PDF manuals ingested into {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
