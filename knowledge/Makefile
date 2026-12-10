#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: Makefile
# @description: Top-level GNU Make build orchestration for the OrdnanceOS Offline Knowledge Base ZIM pipeline (branding assets, source fetching, PDF ingestion, HTML5 rendering, ZIM compilation, and acceptance-gate verification).
# @andMore: License: GPL-3.0; Dependencies: bash, python3, zim-tools, Pillow/cairo/ImageMagick; Target: arm64/x86_64/macOS; Usage: `make -C knowledge fetch assets build-core verify` or `OFFLINE_CURATED_ONLY=1`.
#==========================================
# OrdnanceOS Offline Knowledge Base — ZIM Build Pipeline
SHELL := /usr/bin/env bash
.SHELLFLAGS := -euo pipefail -c

PYTHON ?= python3
MANIFEST ?= manifest.toml
CACHE_DIR ?= build/cache/pdfs
INGEST_DIR ?= build/ingested
HTML_CORE_DIR ?= build/html_core
HTML_PDFS_DIR ?= build/html_pdfs
DIST_DIR ?= build/dist

# Set OFFLINE_CURATED_ONLY=1 to skip remote gov PDF fetching and build a complete
# ZIM strictly from local curated Markdown cards, diagrams, and interactive ICS forms.
OFFLINE_CURATED_ONLY ?= 0
STRICT_HASHES ?= 0
ALLOW_FETCH_ERRORS ?= 1

FETCH_FLAGS := --manifest $(MANIFEST) --cache-dir $(CACHE_DIR)
ifeq ($(OFFLINE_CURATED_ONLY),1)
FETCH_FLAGS += --offline-curated-only
endif
ifeq ($(STRICT_HASHES),1)
FETCH_FLAGS += --strict-hashes
endif
ifeq ($(ALLOW_FETCH_ERRORS),1)
FETCH_FLAGS += --allow-fetch-errors
endif

INGEST_FLAGS := --manifest $(MANIFEST) --cache-dir $(CACHE_DIR) --out-dir $(INGEST_DIR)
ifeq ($(OFFLINE_CURATED_ONLY),1)
INGEST_FLAGS += --offline-curated-only
endif

RENDER_FLAGS := --manifest $(MANIFEST) --ingested-dir $(INGEST_DIR) --html-core-dir $(HTML_CORE_DIR) --html-pdfs-dir $(HTML_PDFS_DIR) --cache-dir $(CACHE_DIR)
ifeq ($(OFFLINE_CURATED_ONLY),1)
RENDER_FLAGS += --offline-curated-only
endif

.PHONY: all assets fetch ingest render build-core build-pdfs verify audit-urls clean help

all: assets fetch build-core verify

help:
	@echo "OrdnanceOS Knowledge Base Pipeline"
	@echo "  make assets                      Convert & optimize official icon/logo branding assets"
	@echo "  make fetch                       Download & SHA-256 verify public-domain PDFs"
	@echo "  make build-core                  Convert assets, render HTML5 site, and build core ZIM"
	@echo "  make build-pdfs                  Package unaltered gov PDFs into Tier-1 ZIM"
	@echo "  make verify                      Run zimcheck, zimsearch, and zero-external-URL audit"
	@echo "  make audit-urls                  Verify 0 external URLs in $(HTML_CORE_DIR)"
	@echo "  make clean                       Remove build artifacts (keeps PDF cache)"
	@echo "  make distclean                   Remove build artifacts including PDF cache"
	@echo "Flags:"
	@echo "  OFFLINE_CURATED_ONLY=1           Skip remote downloads; build curated + ICS forms"
	@echo "  STRICT_HASHES=1                  Fail if any manifest source lacks a pinned SHA-256"

assets:
	./scripts/build_assets.sh

fetch:
	$(PYTHON) scripts/fetch_sources.py $(FETCH_FLAGS)

ingest:
	$(PYTHON) scripts/ingest_pdfs.py $(INGEST_FLAGS)

render: assets ingest
	$(PYTHON) scripts/render_site.py $(RENDER_FLAGS)

build-core: assets render
	./scripts/build_zim.sh core "$(HTML_CORE_DIR)" "$(DIST_DIR)" "$(MANIFEST)"

build-pdfs: assets render
	./scripts/build_zim.sh pdfs "$(HTML_PDFS_DIR)" "$(DIST_DIR)" "$(MANIFEST)"

audit-urls:
	./scripts/verify_zim.sh --audit-urls-only "$(HTML_CORE_DIR)" "$(DIST_DIR)"

verify:
	./scripts/verify_zim.sh "$(HTML_CORE_DIR)" "$(DIST_DIR)"

clean:
	rm -rf $(INGEST_DIR) $(HTML_CORE_DIR) $(HTML_PDFS_DIR) $(DIST_DIR)

distclean: clean
	rm -rf build
