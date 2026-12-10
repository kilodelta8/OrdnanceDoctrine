#!/usr/bin/env python3
#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: fetch_sources.py
# @description: Downloads public-domain U.S. government doctrine PDFs pinned in manifest.toml, validates PDF headers and SHA-256 checksums, and caches them locally for the OrdnanceOS ZIM build pipeline.
# @andMore: License: GPL-3.0 / Public Domain corpus; Dependencies: Python 3.11+ (tomllib or tomli); Target: arm64/x86_64/macOS build hosts; Supports --offline-curated-only and --strict-hashes for deterministic air-gapped CI builds.
#==========================================
"""@file fetch_sources.py
@brief Fetch and SHA-256 verify public-domain U.S. government doctrine manuals from manifest.toml.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


## @brief HTTP User-Agent identifying the OrdnanceOS offline doctrine archiver.
USER_AGENT = "OrdnanceOS-KnowledgePipeline/2026.12 (+public-domain-offline-archive)"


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


def download_file(url: str, dest: Path, timeout: int = 45) -> None:
    """@brief Atomically download a remote PDF to a .part staging file, verify the %PDF- header, and rename.
    @param url Upstream public-domain government PDF URL.
    @param dest Destination cache file path.
    @param timeout Network socket timeout in seconds.
    @throws ValueError If the downloaded payload lacks a valid %PDF- magic header.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        # Sanity check PDF magic header
        with tmp.open("rb") as chk:
            header = chk.read(5)
        if header != b"%PDF-":
            raise ValueError(f"Downloaded payload from {url} is not a valid PDF (header={header!r})")
        tmp.replace(dest)
    except Exception:
        if tmp.exists():
            tmp.unlink()
        raise


def update_manifest_hashes(manifest_path: Path, hashes: dict[str, str]) -> None:
    """Safely fill in empty sha256 entries in manifest.toml while preserving comments."""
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
        help="Continue if an upstream government PDF URL temporarily returns HTTP error/timeout.",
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
    failed: list[dict[str, str]] = []
    computed_hashes: dict[str, str] = {}

    for src in sources:
        src_id = src["id"]
        url = src["url"]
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

        print(f"[fetch] Downloading {src_id} <- {url}")
        try:
            download_file(url, dest, timeout=args.timeout)
            actual = sha256_file(dest)
            if expected_sha and actual != expected_sha:
                dest.unlink(missing_ok=True)
                msg = f"SHA-256 MISMATCH for {src_id}: expected {expected_sha}, got {actual}"
                print(f"[fetch] ERROR: {msg}", file=sys.stderr)
                return 3
            computed_hashes[src_id] = actual
            fetched.append({"id": src_id, "file": str(dest), "sha256": actual, "status": "downloaded"})
            print(f"[fetch] OK {src_id} (sha256={actual[:16]}...)")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            print(f"[fetch] WARN: Failed to fetch {src_id}: {exc}", file=sys.stderr)
            failed.append({"id": src_id, "url": url, "error": str(exc)})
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
