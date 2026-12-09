# OrdnanceOS Offline Knowledge Base (`ordnance-knowledge`)

Power-cut-safe, air-gapped, full-text-searchable Kiwix ZIM server and public-domain civil defense doctrine pipeline for **OrdnanceOS** (`arm64` Raspberry Pi 5 and `x86_64` Ubuntu GNOME/MATE).

## Architecture Overview

- **3-Partition Power-Cut Safety (`overlayroot`):**
  - **Tier 0 (Baked Core — RootFS `p2`):** `/usr/share/ordnance/zims/ordnance-doctrine-core.zim` survives `/data` unmount, corruption, or cryptographic erasure.
  - **Tier 1 (Field Pack — `/data/kiwix/field/`):** `ordnance-doctrine-pdfs.zim`, `wikimed_en_all_maxi`, `wikipedia_en_top_nopic`, `ifixit_en_all`, `appropedia_en_all`.
  - **Tier 2 (Base Archive — `/data/kiwix/base/`):** `wikipedia_en_all_maxi`, `wikivoyage_en_all`, StackExchange, Project Gutenberg.
  - **Removable Media:** `/media/ordnance-usb/zims/*.zim` auto-indexed via `udev` + `ordnance-kiwix-usb-reindex.service`.
  - **Project NOMAD Coexistence:** Shared read-only bind-mount of `/data/kiwix` with canonical-path deduplication (see [docs/project-nomad-coexistence.md](docs/project-nomad-coexistence.md)).
- **Dual-Layer ZIM Packaging:**
  - `ordnance-doctrine-core.zim`: Clean, responsive HTML5 pages, curated quick-reference cards, inline SVG diagrams, and offline fillable ICS forms (`201`, `205`, `205A`, `213`, `214`, `309`), compiled with `zimwriterfs --withFullTextIndex`.
  - `ordnance-doctrine-pdfs.zim`: Unaltered U.S. government public-domain PDFs cross-linked from Tier 0 HTML5 pages when Tier 1 is mounted.
- **Zero External Network Leakage:** Zero `http://`, `https://`, CDN, or Google Fonts references inside `ordnance-doctrine-core.zim`; `kiwix-serve` binds strictly to `127.0.0.1:8088` with `--blockexternal`.
- **Atomic `tmpfs` Library:** `/run/ordnance-kiwix/library.xml` is generated via `kiwix-manage`, validated with `xmllint --noout`, and atomically swapped via `mv -f`.
- **EMCON & Red-Light Night Vision Coupling:** Nginx (`wiki.ordnance.local` on `10.88.0.1:80`) includes `/run/ordnance/emcon-wiki.conf` and `/run/ordnance/theme-wiki.conf` managed atomically by `ordnanced` (`OrdnanceBus`), blocking LAN access under `EMCON-SILENT` while keeping `127.0.0.1:8088` live and injecting `/_ordnance/redlight.css` across all ZIMs when Red-Light Mode is enabled.
- **OPSEC Separation:** Zero operator PII or unit frequencies in ZIMs; all operator-specific data lives in LUKS2-encrypted `/data/ordnance-local/`.

## Quick Start

```bash
# Build & verify HTML5 doctrine core offline (curated cards + fillable ICS forms)
make -C knowledge fetch render audit-urls OFFLINE_CURATED_ONLY=1

# Full ZIM build on Linux (requires zim-tools + knowledge/requirements.txt)
make -C knowledge fetch build-core verify

# Build Debian runtime package (Ubuntu/Debian)
(cd packages/ordnance-knowledge && dpkg-buildpackage -us -uc -b)

# Validate Ordnancefile & run automated tests
python3 -m ordnancefile.schema Ordnancefile.example
python3 -m unittest discover -s tests -v
```
