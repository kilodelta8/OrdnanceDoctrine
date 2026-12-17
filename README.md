<p align="center">
  <img src="docs/assets/img/ordnance-knowledge-logo.png" alt="Ordnance Knowledge" width="440">
</p>

<h3 align="center">Air-Gapped Civil Defense, AUXCOMM, DSCA &amp; Tactical Doctrine for OrdnanceOS &amp; macOS</h3>

<p align="center">
  <a href="https://github.com/kilodelta8/OrdnanceDoctrine/actions/workflows/build-release.yml">
    <img src="https://github.com/kilodelta8/OrdnanceDoctrine/actions/workflows/build-release.yml/badge.svg" alt="Build &amp; Release">
  </a>
  <a href="https://github.com/kilodelta8/OrdnanceDoctrine/actions/workflows/deploy-pages.yml">
    <img src="https://github.com/kilodelta8/OrdnanceDoctrine/actions/workflows/deploy-pages.yml/badge.svg" alt="Deploy GitHub Pages">
  </a>
  <a href="https://github.com/kilodelta8/OrdnanceDoctrine/releases/latest">
    <img src="https://img.shields.io/github/v/release/kilodelta8/OrdnanceDoctrine?color=6B7A4A&label=latest%20release" alt="Latest Release">
  </a>
  <a href="https://kilodelta8.github.io/OrdnanceDoctrine/">
    <img src="https://img.shields.io/badge/docs-GitHub%20Pages-6B7A4A" alt="GitHub Pages">
  </a>
</p>

<p align="center">
  <a href="https://kilodelta8.github.io/OrdnanceDoctrine/"><strong>Project Site &amp; Downloads</strong></a> ·
  <a href="https://kilodelta8.github.io/OrdnanceDoctrine/api/"><strong>API Reference (Doxygen)</strong></a> ·
  <a href="https://github.com/kilodelta8/OrdnanceDoctrine/releases/latest"><strong>Latest Release</strong></a> ·
  <a href="docs/project-nomad-coexistence.md"><strong>Project NOMAD Guide</strong></a> ·
  <a href="https://kilodelta8.github.io/OrdnanceOS/"><strong>OrdnanceOS</strong></a>
</p>

---

> **⚠️ UNDER DEVELOPMENT — USE / INSTALL AT YOUR OWN RISK**
> This software is actively under development. Features may be incomplete, unstable, or subject to breaking changes. Use, build, or install at your own risk.

> **🔄 CHECK BACK SOON AND OFTEN**
> Updates, fixes, and new features are regularly being pushed to new versions and Git release tags. Check back frequently for the latest releases.

> **🧪 LOOKING FOR TESTERS**
> We are actively looking for community testers to help break, verify, and improve the Ordnance Ecosystem. If you'd like to contribute test reports, explore the projects here:
> - **OrdnanceOS:** [https://kilodelta8.github.io/OrdnanceOS/](https://kilodelta8.github.io/OrdnanceOS/) (Source: [github.com/kilodelta8/OrdnanceOS](https://github.com/kilodelta8/OrdnanceOS))
> - **KiloCW:** [https://kilodelta8.github.io/KiloCW/](https://kilodelta8.github.io/KiloCW/) (Source: [github.com/kilodelta8/KiloCW](https://github.com/kilodelta8/KiloCW))

## Overview

**Ordnance Knowledge (`ordnance-knowledge`)** is the offline-first, power-cut-safe Kiwix ZIM knowledge base and public-domain civil defense doctrine pipeline for **OrdnanceOS** (`arm64` Raspberry Pi 5 and `x86_64` Ubuntu GNOME/MATE) and standalone **macOS** field laptops.

- **Dual-Layer Full-Text ZIM Packaging:**
  - `ordnance-doctrine-core.zim` — Clean, zero-external-URL HTML5 doctrine pages, 5 hand-written field quick-reference cards, inline tactical SVG diagrams, and offline fillable ICS forms (`201`, `205`, `205A`, `213`, `214`, `309`), indexed with `zimwriterfs --withFullTextIndex`.
  - `ordnance-doctrine-pdfs.zim` — Unaltered U.S. government public-domain PDFs cross-linked from Tier 0 HTML5 pages when Tier 1 is mounted.
- **3-Partition Power-Cut Safety (`overlayroot`):**
  - **Tier 0 (Read-Only RootFS `p2`):** `/usr/share/ordnance/zims/ordnance-doctrine-core.zim` stays 100% functional even if `/data` (`p3`) is unmounted, corrupted, or cryptographically wiped.
  - **Tier 1 (Field Pack):** `/data/kiwix/field/*.zim` (`ordnance-doctrine-pdfs`, `wikimed_en_all_maxi`, `wikipedia_en_top_nopic`, `ifixit_en_all`, `appropedia_en_all`).
  - **Tier 2 (Base Archive):** `/data/kiwix/base/*.zim` (`wikipedia_en_all_maxi`, `wikivoyage_en_all`, StackExchange, Project Gutenberg).
  - **Removable USB Media:** `/media/ordnance-usb/zims/*.zim` auto-indexed via `udev` + `systemd`.
  - **Project NOMAD Coexistence:** Shares `/data/kiwix/` via read-only bind-mount with canonical-path deduplication — see [docs/project-nomad-coexistence.md](docs/project-nomad-coexistence.md).
- **Atomic `tmpfs` Library:** `/run/ordnance-kiwix/library.xml` is never written to persistent flash; [ordnance-kiwix-reindex](packages/ordnance-knowledge/usr/bin/ordnance-kiwix-reindex) validates with `xmllint --noout` before atomic swap.
- **EMCON & Universal Red-Light Night Vision:** `kiwix-serve` runs with `--blockexternal` strictly on `127.0.0.1:8088`. [wiki.ordnance.local.conf](packages/ordnance-knowledge/etc/nginx/sites-available/wiki.ordnance.local.conf) proxies LAN `http://wiki.ordnance.local` (`10.88.0.1:80`) with `OrdnanceBus` ([ordnanced/](ordnanced/include/ordnance/knowledge_handler.hpp)) hooks that block LAN under `EMCON-SILENT` while keeping loopback live and inject [redlight.css](packages/ordnance-knowledge/usr/share/ordnance/static/redlight.css) via `sub_filter` across **all** ZIMs (including stock Wikipedia and WikiMed).
- **OPSEC Separation:** Public-domain ZIMs contain zero operator PII or unit frequencies; operator configs and exported ICS-205/213 JSON files remain strictly in LUKS2-encrypted `/data/ordnance-local/`.

---

## Downloads

Download verified release artifacts (`SHA256SUMS` + optional `SHA256SUMS.asc`) from the [GitHub Pages download portal](https://kilodelta8.github.io/OrdnanceDoctrine/#downloads) or [Latest GitHub Release](https://github.com/kilodelta8/OrdnanceDoctrine/releases/latest):

| Artifact | Platform | Description |
| :--- | :--- | :--- |
| `ordnance-doctrine-core.zim` | Any Kiwix Client | Tier-0 full-text HTML5 doctrine core + fillable ICS forms |
| `ordnance-knowledge_*.deb` | OrdnanceOS / Debian / Ubuntu (`arm64`, `x86_64`) | Hardened `kiwix-serve` systemd unit, atomic reindexer, udev USB rule, EMCON/Red-Light Nginx proxy & desktop entry |
| `ordnance-knowledge-macos.dmg` | macOS 13+ | Standalone `Ordnance Knowledge.app` bundling `kiwix-serve`, `kiwix-manage`, and `ordnance-doctrine-core.zim` |
| `SHA256SUMS` | All | Cryptographic checksums for air-gapped verification |

---

## Quickstart

### 1. OrdnanceOS / Debian / Ubuntu (`arm64` & `x86_64`)

```bash
# Install the runtime package (pulls kiwix-tools, nginx, libxml2-utils)
sudo apt install ./ordnance-knowledge_*.deb

# Install the baked Tier-0 Core ZIM onto rootfs
sudo install -m 0644 ordnance-doctrine-core.zim /usr/share/ordnance/zims/ordnance-doctrine-core.zim

# Atomically rebuild /run/ordnance-kiwix/library.xml and reload service
sudo ordnance-kiwix-reindex

# Open locally (always live even under EMCON-SILENT)
xdg-open http://127.0.0.1:8088
```

Optional Tier-1/Tier-2 packs can be managed declaratively via [Ordnancefile.example](Ordnancefile.example) and [tools/ordnance-packs](tools/ordnance-packs):

```bash
./tools/ordnance-packs --ordnancefile Ordnancefile.example validate
sudo ./tools/ordnance-packs install wikimed_en_all_maxi.zim --tier tier1
```

### 2. macOS Standalone App

1. Download `ordnance-knowledge-macos.dmg` from the [Latest Release](https://github.com/kilodelta8/OrdnanceDoctrine/releases/latest).
2. Open the `.dmg` and drag **Ordnance Knowledge.app** into **Applications**.
3. Launch **Ordnance Knowledge.app** — it starts bundled `kiwix-serve` on `127.0.0.1:8088` (`--blockexternal`) and opens `http://127.0.0.1:8088` in your browser.
4. *(Optional)* Drop additional ZIM archives (`wikimed_en_all_maxi.zim`, `wikipedia_en_top_nopic.zim`, `ifixit_en_all.zim`, `ordnance-doctrine-pdfs.zim`) into `~/OrdnanceKnowledge/zims/` and relaunch the app to auto-index them.

### 3. Building from Source

```bash
# 1. Install Python dependencies (PyMuPDF, Markdown, Jinja2, BeautifulSoup4, Pillow)
python3 -m venv .venv
.venv/bin/pip install -r knowledge/requirements.txt

# 2. Build branding assets, fetch public-domain manuals, build Tier-0 ZIM, and run all gates
#    (requires zim-tools & libxml2-utils on Linux; add OFFLINE_CURATED_ONLY=1 for offline builds)
make -C knowledge PYTHON="${PWD}/.venv/bin/python" fetch assets build-core verify

# 3. Build Debian runtime package (Ubuntu / Debian)
(cd packages/ordnance-knowledge && dpkg-buildpackage -us -uc -b)

# 4. Build macOS standalone .app and .dmg (macOS)
./packaging/macos/build_macos.sh --zim knowledge/build/dist/ordnance-doctrine-core.zim --out-dir dist

# 5. Run C++20 OrdnanceBus & Python unit/integration test suites
cmake -S ordnanced -B ordnanced/build && cmake --build ordnanced/build && ctest --test-dir ordnanced/build --output-on-failure
python3 -m unittest discover -s tests -v
```

---

## Repository Layout

| Path | Purpose |
| :--- | :--- |
| [knowledge/](knowledge/Makefile) | ZIM build pipeline (`manifest.toml`, `scripts/`, `templates/`, `static/`, `curated/` quick-reference cards) |
| [packages/ordnance-knowledge/](packages/ordnance-knowledge/debian/control) | Debian runtime package (`ordnance-kiwix-reindex`, `systemd`, `udev`, `nginx`, `hicolor` icons, `.desktop` launcher) |
| [packaging/macos/build_macos.sh](packaging/macos/build_macos.sh) | macOS standalone `.app`, `AppIcon.icns`, tarball, and `.dmg` packager |
| [ordnancefile/](ordnancefile/schema.py) & [tools/ordnance-packs](tools/ordnance-packs) | `Ordnancefile` `[knowledge]` / `[knowledge.packs]` schema validator & tiered ZIM pack CLI |
| [ordnanced/](ordnanced/include/ordnance/knowledge_handler.hpp) | C++20 & Python `OrdnanceBus` `knowledge.search` IPC handler + EMCON / Red-Light Nginx hooks |
| [ordnance-control-center/](ordnance-control-center/knowledge_panel.py) | GTK4 & web UI Knowledge / Doctrine inventory panel and quick-launch bar |
| [docs/](docs/index.html) | Static GitHub Pages site (`docs/index.html`, tactical olive CSS, dynamic release downloader) |
| [Doxyfile](Doxyfile) | Doxygen configuration generating API documentation for [GitHub Pages `/api/`](https://kilodelta8.github.io/OrdnanceDoctrine/api/) |
| [.github/workflows/](.github/workflows/build-release.yml) | Multi-platform CI/CD (`build-release.yml`, `deploy-pages.yml`, `build-doctrine-zim.yml`) |

---

## OrdnanceOS Ecosystem

- **[OrdnanceOS](https://github.com/kilodelta8/OrdnanceOS)** ([Site](https://kilodelta8.github.io/OrdnanceOS/)) — Offline-first tactical Linux distribution for Raspberry Pi 5 (`arm64`) and Ubuntu (`x86_64`).
- **[OrdnanceMesh](https://github.com/kilodelta8/OrdnanceMesh)** — Tactical LoRa / Meshtastic mesh coordination and bridge tooling.
- **[KiloCW](https://github.com/kilodelta8/KiloCW)** — High-speed tactical CW / Morse training and field copy utility.
- **[Ordnance Knowledge Pages](https://kilodelta8.github.io/OrdnanceDoctrine/)** — Static download portal and architecture reference ([Doxygen API Docs](https://kilodelta8.github.io/OrdnanceDoctrine/api/)).
