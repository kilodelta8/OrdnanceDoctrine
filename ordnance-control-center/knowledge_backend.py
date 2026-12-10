#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: knowledge_backend.py
# @description: Headless inventory, SHA-256 checksum verifier, USB reindex trigger, and loopback quick-launch action controller for the ordnance-control-center Knowledge / Doctrine tab.
# @andMore: License: GPL-3.0; Dependencies: Python 3.11+ stdlib, ordnance-kiwix-reindex; Target: arm64 (RPi 5) / x86_64 (Ubuntu GNOME/MATE); Security: All quick-launch links target loopback http://127.0.0.1:8088.
#==========================================
"""@file knowledge_backend.py
@brief Backend ZIM inventory and action controller for ordnance-control-center Knowledge / Doctrine view.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class ZimInventoryItem:
    tier: str
    tier_badge: str
    filename: str
    stem: str
    path: str
    size_bytes: int
    size_human: str
    sha256_status: str
    sha256_prefix: str


@dataclass(frozen=True)
class QuickLaunchAction:
    id: str
    label: str
    subtitle: str
    url: str
    available: bool


TIER_BADGES = {
    "tier0": "TIER 0 · ROOTFS CORE",
    "tier1": "TIER 1 · FIELD PACK",
    "tier2": "TIER 2 · BASE ARCHIVE",
    "usb": "USB · REMOVABLE",
}


def format_bytes(num_bytes: int) -> str:
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{num_bytes} B"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_dir_checksums(directory: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    sums_file = directory / "SHA256SUMS"
    if sums_file.is_file():
        for line in sums_file.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                result[Path(parts[1].lstrip("*")).name] = parts[0].lower()
    for sc in directory.glob("*.zim.sha256"):
        tokens = sc.read_text(encoding="utf-8", errors="replace").strip().split()
        if tokens:
            result[sc.name.removesuffix(".sha256")] = tokens[0].lower()
    return result


class KnowledgeInventoryService:
    """Provides live ZIM tier inventory, SHA-256 verification, USB reindexing, and quick-launch URLs."""

    def __init__(
        self,
        tier0_dir: Path | None = None,
        tier1_dir: Path | None = None,
        tier2_dir: Path | None = None,
        usb_dir: Path | None = None,
        reindex_bin: str | None = None,
        kiwix_base_url: str = "http://127.0.0.1:8088",
    ) -> None:
        self.tier0_dir = tier0_dir or Path(os.environ.get("ORDNANCE_TIER0_DIR", "/usr/share/ordnance/zims"))
        self.tier1_dir = tier1_dir or Path(os.environ.get("ORDNANCE_TIER1_DIR", "/data/kiwix/field"))
        self.tier2_dir = tier2_dir or Path(os.environ.get("ORDNANCE_TIER2_DIR", "/data/kiwix/base"))
        self.usb_dir = usb_dir or Path(os.environ.get("ORDNANCE_USB_DIR", "/media/ordnance-usb/zims"))
        self.reindex_bin = reindex_bin or os.environ.get(
            "ORDNANCE_REINDEX_BIN", "/usr/local/bin/ordnance-kiwix-reindex"
        )
        self.kiwix_base_url = kiwix_base_url.rstrip("/")

    def list_inventory(self, compute_sha256: bool = False) -> list[ZimInventoryItem]:
        tiers = [
            ("tier0", self.tier0_dir),
            ("tier1", self.tier1_dir),
            ("tier2", self.tier2_dir),
            ("usb", self.usb_dir),
        ]
        items: list[ZimInventoryItem] = []
        seen_real: set[str] = set()

        for tier_key, directory in tiers:
            if not directory.is_dir():
                continue
            expected_map = _read_dir_checksums(directory)
            for zim in sorted(directory.glob("*.zim")):
                try:
                    real = str(zim.resolve())
                    size = zim.stat().st_size
                except OSError:
                    continue
                if real in seen_real:
                    continue
                seen_real.add(real)

                expected = expected_map.get(zim.name)
                if compute_sha256:
                    actual = _sha256_file(zim)
                    if expected is None:
                        status = "UNPINNED"
                    elif actual == expected:
                        status = "VERIFIED"
                    else:
                        status = "MISMATCH"
                    prefix = actual[:16]
                elif expected is not None:
                    status = "SHA256-PINNED"
                    prefix = expected[:16]
                else:
                    status = "UNVERIFIED"
                    prefix = "—"

                items.append(
                    ZimInventoryItem(
                        tier=tier_key,
                        tier_badge=TIER_BADGES[tier_key],
                        filename=zim.name,
                        stem=zim.stem,
                        path=str(zim),
                        size_bytes=size,
                        size_human=format_bytes(size),
                        sha256_status=status,
                        sha256_prefix=prefix,
                    )
                )
        return items

    def quick_launch_actions(self, inventory: list[ZimInventoryItem] | None = None) -> list[QuickLaunchAction]:
        inv = inventory if inventory is not None else self.list_inventory(compute_sha256=False)
        stems = [item.stem for item in inv]

        core_book = next((s for s in stems if s.startswith("ordnance-doctrine-core")), "ordnance-doctrine-core")
        wikimed_book = next((s for s in stems if "wikimed" in s.lower()), "wikimed_en_all_maxi")
        has_core = any(s.startswith("ordnance-doctrine-core") for s in stems)
        has_wikimed = any("wikimed" in s.lower() for s in stems)

        base = self.kiwix_base_url
        return [
            QuickLaunchAction(
                id="ics-forms",
                label="ICS Forms",
                subtitle="Fillable ICS 201 / 205 / 205A / 213 / 214 / 309",
                url=f"{base}/content/{core_book}/ics-forms.html",
                available=has_core,
            ),
            QuickLaunchAction(
                id="auxcomm-fog",
                label="AUXCOMM FOG",
                subtitle="COML integration, Net Control, Winlink/Mesh/CW",
                url=f"{base}/content/{core_book}/manuals/auxcomm-fog-checklist.html",
                available=has_core,
            ),
            QuickLaunchAction(
                id="hf-cw-eam",
                label="HF/CW/EAM Charts",
                subtitle="CW prosigns, Q-codes, WWV/CHU, NVIS frequencies",
                url=f"{base}/content/{core_book}/manuals/hf-cw-eam-charts.html",
                available=has_core,
            ),
            QuickLaunchAction(
                id="wikimed",
                label="WikiMed",
                subtitle="Offline Medical Encyclopedia (Tier-1 Field Pack)",
                url=f"{base}/content/{wikimed_book}/",
                available=has_wikimed,
            ),
        ]

    def reindex_and_mount_usb(self) -> tuple[bool, str]:
        """Invoke ordnance-kiwix-reindex to atomically refresh /run/ordnance-kiwix/library.xml."""
        if not shutil.which(self.reindex_bin) and not Path(self.reindex_bin).is_file():
            return False, f"Reindex binary not found: {self.reindex_bin}"
        proc = subprocess.run(
            [self.reindex_bin],
            capture_output=True,
            text=True,
            check=False,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, output or ("Reindex succeeded." if proc.returncode == 0 else "Reindex failed.")

    def snapshot_json(self, compute_sha256: bool = False) -> str:
        inv = self.list_inventory(compute_sha256=compute_sha256)
        actions = self.quick_launch_actions(inv)
        return json.dumps(
            {
                "kiwix_url": self.kiwix_base_url,
                "inventory": [asdict(i) for i in inv],
                "quick_launch": [asdict(a) for a in actions],
            },
            indent=2,
        )
