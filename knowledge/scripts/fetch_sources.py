#!/usr/bin/env python3
#==========================================
# @author: John S. Durham
# @date: 12/10/2026
# @file: fetch_sources.py
# @description: Downloads public-domain U.S. government doctrine PDFs pinned in manifest.toml using realistic browser headers, ordered fallback mirror URLs, strict %PDF- magic byte verification, and SHA-256 checksum validation.
# @andMore: License: GPL-3.0 / Public Domain corpus; Dependencies: Python 3.11+ (tomllib or tomli); Target: arm64/x86_64/macOS build hosts; Supports --offline-curated-only, --strict-hashes, and multi-mirror urls = [...] lists in manifest.toml.
#==========================================
"""@file fetch_sources.py
@brief Fetch and SHA-256 verify public-domain U.S. government doctrine manuals with mirror fallback support.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


## @brief Realistic browser User-Agent to avoid WAF/hotlink 403 and HTML splash pages on .gov/.mil portals.
BROWSER_USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
## @brief HTTP status codes eligible for retry with exponential backoff.
RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}


def build_request_headers(url: str) -> dict[str, str]:
    """@brief Build browser-compatible HTTP request headers with origin-matched Referer.
    @param url Target PDF download URL.
    @return Dictionary of HTTP headers.
    """
    parsed = urllib.parse.urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}/" if parsed.scheme and parsed.netloc else ""
    headers = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if origin:
        headers["Referer"] = origin
    return headers


def sha256_file(path: Path) -> str:
    """@brief Compute the lowercase hexadecimal SHA-256 digest of a file using 1 MiB streaming chunks.
    @param path Filesystem path to the file to hash.
    @return Hexadecimal SHA-256 digest string.
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_source_urls(src: dict) -> list[str]:
    """@brief Return ordered list of primary and fallback mirror URLs for a manifest source entry.
    @param src Parsed TOML source table from manifest.toml.
    @return Non-empty deduplicated list of candidate download URLs.
    """
    urls: list[str] = []
    if isinstance(src.get("urls"), list):
        for u in src["urls"]:
            if isinstance(u, str) and u.strip() and u.strip() not in urls:
                urls.append(u.strip())
    single = src.get("url")
    if isinstance(single, str) and single.strip() and single.strip() not in urls:
        urls.insert(0, single.strip())
    return urls


def download_file(
    url: str,
    dest: Path,
    timeout: int = 45,
    opener: Callable[[urllib.request.Request, int], object] | None = None,
    max_retries: int = 2,
    backoff_base: float = 1.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> None:
    """@brief Atomically download a remote PDF to a .part staging file with 429/5xx exponential backoff, verify %PDF- magic bytes, and rename.
    @param url Upstream public-domain government PDF or archive mirror URL.
    @param dest Destination cache file path.
    @param timeout Network socket timeout in seconds.
    @param opener Optional injectable HTTP opener for unit testing.
    @param max_retries Maximum retry count on HTTP 429/5xx transient failures (default: 2).
    @param backoff_base Base delay in seconds for exponential backoff.
    @param sleep_fn Sleep callable (injectable for deterministic unit tests).
    @throws ValueError If the downloaded payload lacks a valid %PDF- magic header.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    open_fn = opener or (lambda r, t: urllib.request.urlopen(r, timeout=t))

    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, headers=build_request_headers(url))
        try:
            with open_fn(req, timeout) as resp, tmp.open("wb") as out:  # type: ignore[union-attr]
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            # Strict %PDF- magic header verification (rejects HTML WAF/404 pages such as b'\r\n\r\n<')
            with tmp.open("rb") as chk:
                header = chk.read(5)
            if header != b"%PDF-":
                raise ValueError(f"Downloaded payload from {url} is not a valid PDF (header={header!r})")
            tmp.replace(dest)
            return
        except urllib.error.HTTPError as exc:
            if tmp.exists():
                tmp.unlink()
            if exc.code in RETRYABLE_HTTP_CODES and attempt < max_retries:
                delay = backoff_base * (2**attempt)
                print(
                    f"[fetch] Transient HTTP {exc.code} for {url}; retrying in {delay:.1f}s ({attempt + 1}/{max_retries})...",
                    file=sys.stderr,
                )
                sleep_fn(delay)
                continue
            raise
        except Exception:
            if tmp.exists():
                tmp.unlink()
            raise


def fetch_with_mirrors(
    src_id: str,
    urls: list[str],
    dest: Path,
    timeout: int = 45,
    opener: Callable[[urllib.request.Request, int], object] | None = None,
) -> tuple[str, list[str]]:
    """@brief Attempt each URL in ordered fallback list until a verified %PDF- payload is downloaded.
    @param src_id Logical source ID for logging.
    @param urls Ordered candidate URLs (primary gov URL followed by mirrors).
    @param dest Destination cache file path.
    @param timeout Socket timeout per URL in seconds.
    @param opener Optional injectable HTTP opener for testing.
    @return Tuple of (winning_url, list_of_errors_from_earlier_mirrors).
    @throws RuntimeError If all mirrors fail.
    """
    errors: list[str] = []
    for idx, url in enumerate(urls, start=1):
        try:
            print(f"[fetch] Trying {src_id} [{idx}/{len(urls)}] <- {url}")
            download_file(url, dest, timeout=timeout, opener=opener)
            return url, errors
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            err_msg = f"{url} -> {exc}"
            errors.append(err_msg)
            print(f"[fetch] Mirror {idx}/{len(urls)} failed for {src_id}: {exc}", file=sys.stderr)
    raise RuntimeError("; ".join(errors) if errors else "No download URLs configured")


def update_manifest_hashes(manifest_path: Path, hashes: dict[str, str]) -> None:
    """@brief Fill in sha256 entries in manifest.toml while preserving comments and structure.
    @param manifest_path Path to manifest.toml.
    @param hashes Mapping of source id -> lowercase hex SHA-256 digest.
    """
    lines = manifest_path.read_text(encoding="utf-8").splitlines(keepends=True)
    current_id: str | None = None
    updated = 0
    out_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("id = "):
            current_id = stripped.split("=", 1)[1].strip().strip('"')
        elif stripped.startswith("sha256 = ") and current_id in hashes:
            line = f'sha256 = "{hashes[current_id]}"\n'
            updated += 1
        out_lines.append(line)
    manifest_path.write_text("".join(out_lines), encoding="utf-8")
    print(f"[fetch] Updated {updated} SHA-256 entries in {manifest_path}")


def main() -> int:
    """@brief CLI entrypoint for fetching and verifying public-domain manuals from manifest.toml."""
    parser = argparse.ArgumentParser(description="Fetch & verify public-domain manuals from manifest.toml")
    parser.add_argument("--manifest", type=Path, default=Path("manifest.toml"))
    parser.add_argument("--cache-dir", type=Path, default=Path("build/cache/pdfs"))
    parser.add_argument(
        "--offline-curated-only",
        action="store_true",
        help="Skip all remote downloads; use curated Markdown cards only.",
    )
    parser.add_argument(
        "--strict-hashes",
        action="store_true",
        help="Fail if any source lacks a pinned SHA-256 hash in manifest.toml.",
    )
    parser.add_argument(
        "--allow-fetch-errors",
        action="store_true",
        help="Continue if an upstream government PDF URL and its fallback mirrors temporarily fail.",
    )
    parser.add_argument(
        "--update-hashes",
        action="store_true",
        help="Write computed SHA-256 digests back into manifest.toml after fetching.",
    )
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()

    with args.manifest.open("rb") as f:
        manifest = tomllib.load(f)

    args.cache_dir.mkdir(parents=True, exist_ok=True)
    report_path = args.cache_dir / "fetch-report.json"

    if args.offline_curated_only:
        print("[fetch] --offline-curated-only enabled: skipping remote government PDF downloads.")
        report_path.write_text(
            json.dumps({"mode": "offline-curated-only", "fetched": [], "failed": []}, indent=2),
            encoding="utf-8",
        )
        return 0

    sources = manifest.get("sources", [])
    fetched: list[dict[str, str]] = []
    failed: list[dict[str, object]] = []
    computed_hashes: dict[str, str] = {}

    for src in sources:
        src_id = src["id"]
        urls = get_source_urls(src)
        filename = src["filename"]
        expected_sha = (src.get("sha256") or "").strip().lower()
        dest = args.cache_dir / filename

        if args.strict_hashes and not expected_sha:
            print(f"[fetch] ERROR: {src_id} has no pinned sha256 and --strict-hashes is active.", file=sys.stderr)
            return 2

        if dest.exists():
            actual = sha256_file(dest)
            if expected_sha and actual != expected_sha:
                print(
                    f"[fetch] Cache hash mismatch for {src_id} ({actual[:12]} != {expected_sha[:12]}), re-downloading...",
                    file=sys.stderr,
                )
                dest.unlink()
            else:
                print(f"[fetch] CACHED {src_id} ({dest.name}, sha256={actual[:12]}...)")
                computed_hashes[src_id] = actual
                fetched.append({"id": src_id, "file": str(dest), "sha256": actual, "status": "cached"})
                continue

        try:
            winning_url, _prior_errors = fetch_with_mirrors(src_id, urls, dest, timeout=args.timeout)
            actual = sha256_file(dest)
            if expected_sha and actual != expected_sha:
                dest.unlink(missing_ok=True)
                msg = f"SHA-256 MISMATCH for {src_id}: expected {expected_sha}, got {actual}"
                print(f"[fetch] ERROR: {msg}", file=sys.stderr)
                return 3
            computed_hashes[src_id] = actual
            fetched.append(
                {
                    "id": src_id,
                    "file": str(dest),
                    "url": winning_url,
                    "sha256": actual,
                    "status": "downloaded",
                }
            )
            print(f"[fetch] OK {src_id} <- {winning_url} (sha256={actual[:16]}...)")
        except RuntimeError as exc:
            print(f"[fetch] WARN: All mirrors failed for {src_id}: {exc}", file=sys.stderr)
            failed.append({"id": src_id, "urls": urls, "error": str(exc)})
            if not args.allow_fetch_errors:
                return 1

    if args.update_hashes and computed_hashes:
        update_manifest_hashes(args.manifest, computed_hashes)

    report = {
        "mode": "online",
        "total_sources": len(sources),
        "fetched_count": len(fetched),
        "failed_count": len(failed),
        "fetched": fetched,
        "failed": failed,
    }
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[fetch] Complete: {len(fetched)}/{len(sources)} manuals available ({len(failed)} unavailable).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
