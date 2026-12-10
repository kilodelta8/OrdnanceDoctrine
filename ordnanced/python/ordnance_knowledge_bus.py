#!/usr/bin/env python3
#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: ordnance_knowledge_bus.py
# @description: Python reference OrdnanceBus (ordnanced) IPC bridge implementing knowledge.search, OPDS v2 catalog queries against loopback kiwix-serve, and atomic Nginx EMCON-SILENT / Red-Light Night Vision state hooks.
# @andMore: License: GPL-3.0; Dependencies: Python 3.11+ stdlib; Target: arm64/x86_64/macOS; Security: Refuses non-loopback Kiwix URLs and disables ambient HTTP proxies via ProxyHandler({}).
#==========================================
"""@file ordnance_knowledge_bus.py
@brief OrdnanceBus (ordnanced) Python IPC handler for local Kiwix search and EMCON/Red-Light Nginx hooks.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from html import unescape
from pathlib import Path
from typing import Callable


TAG_RE = re.compile(r"<[^>]+>")
LI_RE = re.compile(r"<li[^>]*>(.*?)</li>", re.IGNORECASE | re.DOTALL)
A_RE = re.compile(r'<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
CITE_RE = re.compile(r"<cite[^>]*>(.*?)</cite>", re.IGNORECASE | re.DOTALL)
BOOK_RE = re.compile(r"^/(?:content/)?([^/]+)/")


@dataclass
class SearchHit:
    title: str
    path: str
    url: str
    book: str
    snippet: str


@dataclass
class CatalogBook:
    id: str
    title: str
    name: str
    language: str
    summary: str


def _strip_html(raw: str) -> str:
    return re.sub(r"\s+", " ", unescape(TAG_RE.sub("", raw))).strip()


def _atomic_write(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".tmp.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _default_reload_nginx() -> bool:
    check = subprocess.run(["nginx", "-t"], capture_output=True, check=False)
    if check.returncode != 0:
        return False
    res = subprocess.run(["systemctl", "reload", "nginx.service"], capture_output=True, check=False)
    if res.returncode == 0:
        return True
    return subprocess.run(["nginx", "-s", "reload"], capture_output=True, check=False).returncode == 0


class OrdnanceKnowledgeBus:
    def __init__(
        self,
        kiwix_base_url: str = "http://127.0.0.1:8088",
        run_dir: Path = Path("/run/ordnance"),
        nginx_reloader: Callable[[], bool] | None = None,
        reload_nginx: bool = True,
        http_getter: Callable[[str, float], bytes] | None = None,
    ) -> None:
        parsed = urllib.parse.urlparse(kiwix_base_url)
        if parsed.hostname not in {"127.0.0.1", "::1", "localhost"}:
            raise ValueError(f"Hard constraint: kiwix_base_url must be loopback, got {kiwix_base_url!r}")
        self.kiwix_base_url = kiwix_base_url.rstrip("/")
        self.run_dir = Path(run_dir)
        self.emcon_conf = self.run_dir / "emcon-wiki.conf"
        self.theme_conf = self.run_dir / "theme-wiki.conf"
        self._reload_enabled = reload_nginx
        self._reloader = nginx_reloader or _default_reload_nginx
        # Never route loopback 127.0.0.1 Kiwix requests through any ambient HTTP proxy
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._http_getter = http_getter

    def _fetch_bytes(self, url: str, timeout: float) -> bytes:
        if self._http_getter is not None:
            return self._http_getter(url, timeout)
        with self._opener.open(url, timeout=timeout) as resp:
            return resp.read()

    def on_emcon_changed(self, mode: str) -> bool:
        silent = mode.upper() in {"EMCON-SILENT", "SILENT"}
        if silent:
            content = (
                "# Managed by ordnanced (OrdnanceBus) — EMCON-SILENT ACTIVE\n"
                "allow 127.0.0.1;\n"
                "allow ::1;\n"
                "deny all;\n"
            )
        else:
            content = "# Managed by ordnanced (OrdnanceBus) — EMCON-NORMAL\nallow all;\n"
        _atomic_write(self.emcon_conf, content)
        return self._reloader() if self._reload_enabled else True

    def on_redlight_changed(self, enabled: bool) -> bool:
        if enabled:
            content = (
                "# Managed by ordnanced (OrdnanceBus) — RED-LIGHT NIGHT VISION ACTIVE\n"
                "sub_filter_once off;\n"
                "sub_filter_types text/html;\n"
                "sub_filter '<html' '<html data-theme=\"red\"';\n"
                "sub_filter '</head>' '<link rel=\"stylesheet\" href=\"/_ordnance/redlight.css\"></head>';\n"
            )
        else:
            content = "# Managed by ordnanced (OrdnanceBus) — TACTICAL DARK DEFAULT\n"
        _atomic_write(self.theme_conf, content)
        return self._reloader() if self._reload_enabled else True

    def list_catalog(self, timeout: float = 3.0) -> list[CatalogBook]:
        url = f"{self.kiwix_base_url}/catalog/v2/entries?count=-1"
        try:
            xml_bytes = self._fetch_bytes(url, timeout)
        except (urllib.error.URLError, TimeoutError, OSError):
            return []

        books: list[CatalogBook] = []
        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError:
            return []

        for elem in root.iter():
            if elem.tag.endswith("entry"):
                fields = {"id": "", "title": "", "name": "", "language": "", "summary": ""}
                for child in elem:
                    local = child.tag.split("}")[-1]
                    if local in fields and child.text:
                        fields[local] = child.text.strip()
                books.append(CatalogBook(**fields))
        return books

    def search(self, query: str, limit: int = 10, timeout: float = 3.0) -> dict:
        safe_limit = max(1, min(int(limit), 100))
        qs = urllib.parse.urlencode({"pattern": query, "pageLength": safe_limit})
        url = f"{self.kiwix_base_url}/search?{qs}"
        try:
            body = self._fetch_bytes(url, timeout).decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return {"ok": False, "error": str(exc), "query": query, "results": []}

        hits: list[SearchHit] = []
        for m in LI_RE.finditer(body):
            if len(hits) >= safe_limit:
                break
            li_html = m.group(1)
            am = A_RE.search(li_html)
            if not am:
                continue
            href = am.group(1)
            title = _strip_html(am.group(2))
            if not href or not title or href.startswith("/search?"):
                continue
            cm = CITE_RE.search(li_html)
            snippet = _strip_html(cm.group(1)) if cm else _strip_html(li_html)
            bm = BOOK_RE.match(href)
            book = bm.group(1) if bm else ""
            hits.append(
                SearchHit(
                    title=title,
                    path=href,
                    url=f"{self.kiwix_base_url}{href}",
                    book=book,
                    snippet=snippet,
                )
            )

        catalog = self.list_catalog(timeout=timeout)
        return {
            "ok": True,
            "query": query,
            "limit": safe_limit,
            "total_returned": len(hits),
            "catalog_books": len(catalog),
            "results": [asdict(h) for h in hits],
        }

    def dispatch(self, payload: dict) -> dict:
        method = payload.get("method")
        if method == "knowledge.search":
            q = str(payload.get("query", "")).strip()
            if not q:
                return {"ok": False, "error": "missing query parameter", "results": []}
            return self.search(q, int(payload.get("limit", 10)))
        if method == "knowledge.catalog":
            return {"ok": True, "entries": [asdict(b) for b in self.list_catalog()]}
        if method == "emcon.set":
            mode = str(payload.get("mode", "EMCON-NORMAL"))
            ok = self.on_emcon_changed(mode)
            return {"ok": ok, "mode": "EMCON-SILENT" if "SILENT" in mode.upper() else "EMCON-NORMAL"}
        if method == "theme.redlight.set":
            enabled = bool(payload.get("enabled", False))
            ok = self.on_redlight_changed(enabled)
            return {"ok": ok, "redlight": enabled}
        return {"ok": False, "error": f"unknown method: {method}"}


if __name__ == "__main__":
    import sys

    raw = sys.stdin.read().strip()
    if raw:
        bus = OrdnanceKnowledgeBus(reload_nginx=False)
        print(json.dumps(bus.dispatch(json.loads(raw)), indent=2))
