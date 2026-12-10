#!/usr/bin/env bash
#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: verify_zim.sh
# @description: Enforces mandatory OrdnanceOS ZIM quality gates: zero external URL/CDN/font leakage in html_core, zimcheck --all archive integrity, and zimsearch full-text smoke tests for ICS 205, AUXCOMM, DSCA, MGRS, and tourniquet.
# @andMore: License: GPL-3.0; Dependencies: zim-tools (zimcheck, zimsearch), grep; Target: arm64/x86_64 Linux CI & local hosts (--audit-urls-only supported on macOS).
#==========================================
set -euo pipefail

# Verify OrdnanceOS Knowledge Base ZIM integrity, search indexing, and zero external URL leakage.
# Usage:
#   ./scripts/verify_zim.sh <html_core_dir> <dist_dir>
#   ./scripts/verify_zim.sh --audit-urls-only <html_core_dir> <dist_dir>

AUDIT_ONLY=0
if [[ "${1:-}" == "--audit-urls-only" ]]; then
  AUDIT_ONLY=1
  shift
fi

HTML_CORE_DIR="${1:-build/html_core}"
DIST_DIR="${2:-build/dist}"

echo "=== [Gate 3] Zero External URL Leakage Audit ==="
if [[ ! -d "${HTML_CORE_DIR}" ]]; then
  echo "[verify] ERROR: ${HTML_CORE_DIR} does not exist. Run 'make render' first." >&2
  exit 1
fi

set +e
LEAKS="$(grep -rnE "https?://|//cdn\.|fonts\.googleapis" "${HTML_CORE_DIR}" 2>/dev/null)"
GREP_RC=$?
set -e

if [[ ${GREP_RC} -eq 0 && -n "${LEAKS}" ]]; then
  echo "[verify] FAIL: External URL references detected in ${HTML_CORE_DIR}:" >&2
  echo "${LEAKS}" >&2
  exit 1
fi
echo "[verify] PASS: 0 external URL / CDN / Google Fonts references found in ${HTML_CORE_DIR}."

if [[ ${AUDIT_ONLY} -eq 1 ]]; then
  exit 0
fi

# Locate newest core ZIM
shopt -s nullglob
CORE_ZIMS=("${DIST_DIR}"/ordnance-doctrine-core_*.zim)
shopt -u nullglob

if [[ ${#CORE_ZIMS[@]} -eq 0 ]]; then
  echo "[verify] ERROR: No ordnance-doctrine-core_*.zim found in ${DIST_DIR}." >&2
  exit 1
fi
CORE_ZIM="${CORE_ZIMS[0]}"

echo "=== [Gate 1] ZIM Integrity Check (zimcheck --all) ==="
if ! command -v zimcheck >/dev/null 2>&1; then
  echo "[verify] ERROR: zimcheck not found on PATH. Install zim-tools." >&2
  exit 127
fi
zimcheck --all "${CORE_ZIM}"
echo "[verify] PASS: zimcheck --all passed with 0 errors on ${CORE_ZIM}."

echo "=== [Gate 2] Full-Text Search Verification (zimsearch) ==="
if ! command -v zimsearch >/dev/null 2>&1; then
  echo "[verify] ERROR: zimsearch not found on PATH. Install zim-tools." >&2
  exit 127
fi

QUERIES=("ICS 205" "AUXCOMM" "DSCA" "MGRS" "tourniquet")
for q in "${QUERIES[@]}"; do
  HITS="$(zimsearch "${CORE_ZIM}" "${q}" 2>&1 || true)"
  MATCH_COUNT="$(printf '%s\n' "${HITS}" | grep -cE '(^[0-9]+:|manuals/|ics-forms\.html|categories/|index\.html)' || true)"
  if [[ "${MATCH_COUNT}" -lt 1 ]]; then
    echo "[verify] FAIL: zimsearch returned 0 hits for query: '${q}'" >&2
    echo "${HITS}" >&2
    exit 1
  fi
  echo "[verify] PASS: zimsearch '${q}' -> ${MATCH_COUNT} hit(s)"
done

echo "=== All ZIM Verification Gates Passed ==="
