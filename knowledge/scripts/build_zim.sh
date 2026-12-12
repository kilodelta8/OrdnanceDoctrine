#!/usr/bin/env bash
#==========================================
# @author: John S. Durham
# @date: 12/10/2026
# @file: build_zim.sh
# @description: Compiles staged HTML5 doctrine (Tier 0 core with Xapian --withFullTextIndex and --redirects) or unaltered government PDFs (Tier 1) into Kiwix ZIM archives using zimwriterfs and writes SHA256SUMS.
# @andMore: License: GPL-3.0; Dependencies: zim-tools (zimwriterfs), python3, sha256sum/shasum; Target: arm64/x86_64 Linux build hosts; Passes --favicon=icons/favicon-48.png (with --illustration fallback).
#==========================================
set -euo pipefail

# Build Tier-0 (HTML5 full-text-indexed) or Tier-1 (Archival PDFs) ZIM using zimwriterfs
# Usage: ./scripts/build_zim.sh <core|pdfs> <source_html_dir> <dist_dir> <manifest_toml>

MODE="${1:?Usage: build_zim.sh <core|pdfs> <source_dir> <dist_dir> <manifest.toml>}"
SRC_DIR="${2:?Missing source_dir}"
DIST_DIR="${3:?Missing dist_dir}"
MANIFEST="${4:-manifest.toml}"

if ! command -v zimwriterfs >/dev/null 2>&1; then
  echo "[build_zim] ERROR: zimwriterfs not found on PATH. Install zim-tools (e.g. apt-get install -y zim-tools)." >&2
  exit 127
fi

if [[ ! -d "${SRC_DIR}" ]]; then
  echo "[build_zim] ERROR: Source directory does not exist: ${SRC_DIR}" >&2
  exit 1
fi

mkdir -p "${DIST_DIR}"

# Parse metadata cleanly from manifest.toml via python3 (Bash 3.2+ portable)
META=()
while IFS= read -r line; do
  META+=("${line}")
done < <(python3 - "${MANIFEST}" "${MODE}" <<'PY'
import sys
from pathlib import Path
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

manifest_path, mode = Path(sys.argv[1]), sys.argv[2]
with manifest_path.open("rb") as f:
    m = tomllib.load(f)["metadata"]

if mode == "core":
    prefix = m.get("core_zim_prefix", "ordnance-doctrine-core")
    title = m.get("title", "OrdnanceOS Field Manual")
    desc = m.get("description", "Offline NIMS/ICS, AUXCOMM, DSCA, Signal, Land Nav, and Survival Reference.")
    long_desc = m.get(
        "long_description",
        "Air-gapped Tier-0 doctrine archive for OrdnanceOS with full-text-indexed NIMS/ICS, AUXCOMM, DSCA, Signal, Land Navigation, Field Trauma, Survival manuals, and fillable ICS forms.",
    )
    name = f"{m.get('name', 'ordnance-doctrine')}-core"
elif mode == "pdfs":
    prefix = m.get("pdfs_zim_prefix", "ordnance-doctrine-pdfs")
    title = m.get("pdfs_title", "OrdnanceOS Doctrine PDFs")
    desc = m.get("pdfs_description", "Archival public-domain FEMA, CISA, and US Army civil defense reference PDFs.")
    long_desc = m.get(
        "pdfs_long_description",
        "Unaltered public-domain FEMA, CISA, US Army, and statutory reference PDFs packaged for Tier-1 OrdnanceOS field storage and cross-linked from the Tier-0 core manual.",
    )
    name = f"{m.get('name', 'ordnance-doctrine')}-pdfs"
else:
    raise SystemExit(f"Unsupported mode: {mode}")

print(prefix)
print(m.get("version", "2026.12"))
print(m.get("language", "eng"))
print(title)
print(desc)
print(m.get("creator", "OrdnanceOS"))
print(m.get("publisher", "OrdnanceOS"))
print(name)
print(long_desc)
PY
)

PREFIX="${META[0]}"
VERSION="${META[1]}"
LANG_CODE="${META[2]}"
TITLE="${META[3]}"
DESCRIPTION="${META[4]}"
CREATOR="${META[5]}"
PUBLISHER="${META[6]}"
ZIM_NAME="${META[7]}"
LONG_DESCRIPTION="${META[8]}"

# Enforce strict OpenZIM / libzim 9 metadata limits before invoking zimwriterfs:
#   --title <= 30 chars, --description <= 80 chars, --longDescription >= len(description) and <= 4000 chars
if [[ "${#TITLE}" -gt 30 ]]; then
  echo "[build_zim] ERROR: ZIM --title exceeds OpenZIM 30-char limit (${#TITLE} chars): '${TITLE}'" >&2
  exit 1
fi
if [[ "${#DESCRIPTION}" -gt 80 ]]; then
  echo "[build_zim] ERROR: ZIM --description exceeds OpenZIM 80-char limit (${#DESCRIPTION} chars): '${DESCRIPTION}'" >&2
  exit 1
fi
if [[ "${#LONG_DESCRIPTION}" -lt "${#DESCRIPTION}" || "${#LONG_DESCRIPTION}" -gt 4000 ]]; then
  echo "[build_zim] ERROR: ZIM --longDescription must be between ${#DESCRIPTION} and 4000 chars (got ${#LONG_DESCRIPTION})" >&2
  exit 1
fi
echo "[build_zim] Metadata validated: title=${#TITLE}/30, description=${#DESCRIPTION}/80, longDescription=${#LONG_DESCRIPTION}/4000."

OUT_ZIM="${DIST_DIR}/${PREFIX}_${VERSION}.zim"
LINK_ZIM="${DIST_DIR}/${PREFIX}.zim"
REDIRECTS_TSV="$(dirname "${SRC_DIR}")/redirects.tsv"

# Pass --favicon=icons/favicon-48.png (with --illustration fallback on zim-tools versions that drop --favicon)
ICON_FLAG="--favicon=icons/favicon-48.png"
if ! zimwriterfs --help 2>&1 | grep -q -- '--favicon'; then
  ICON_FLAG="--illustration=icons/favicon-48.png"
fi

EXTRA_ARGS=()
if zimwriterfs --help 2>&1 | grep -q -- '--longDescription'; then
  EXTRA_ARGS+=(--longDescription="${LONG_DESCRIPTION}")
fi
if [[ "${MODE}" == "core" ]]; then
  EXTRA_ARGS+=(--withFullTextIndex)
  if [[ -f "${REDIRECTS_TSV}" ]]; then
    EXTRA_ARGS+=(--redirects "${REDIRECTS_TSV}")
  fi
fi

echo "[build_zim] Building ${OUT_ZIM} from ${SRC_DIR}..."
zimwriterfs \
  --welcome="index.html" \
  "${ICON_FLAG}" \
  --language="${LANG_CODE}" \
  --title="${TITLE}" \
  --description="${DESCRIPTION}" \
  --creator="${CREATOR}" \
  --publisher="${PUBLISHER}" \
  --name="${ZIM_NAME}" \
  --tags="ordnanceos;doctrine;ics;auxcomm;dsca;offline;_ftindex:yes" \
  "${EXTRA_ARGS[@]}" \
  "${SRC_DIR}" \
  "${OUT_ZIM}"

ln -sfn "$(basename "${OUT_ZIM}")" "${LINK_ZIM}"

# Generate SHA256SUMS cleanly on both Linux (sha256sum) and macOS (shasum)
(
  cd "${DIST_DIR}"
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum ./*_"${VERSION}".zim > SHA256SUMS
  else
    shasum -a 256 ./*_"${VERSION}".zim > SHA256SUMS
  fi
)

echo "[build_zim] Built ${OUT_ZIM} ($(du -h "${OUT_ZIM}" | awk '{print $1}'))"
echo "[build_zim] Updated ${DIST_DIR}/SHA256SUMS"
