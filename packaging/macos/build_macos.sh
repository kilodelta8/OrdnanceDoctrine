#!/usr/bin/env bash
#==========================================
# @author: John S. Durham
# @date: 12/10/2026
# @file: build_macos.sh
# @description: Builds a self-contained macOS Ordnance Knowledge.app bundle (bundled kiwix-serve/kiwix-manage + dylibs, AppIcon.icns via sips/iconutil, Tier-0 core ZIM, loopback launcher) and packages it into a drag-and-drop DMG and tarball.
# @andMore: License: GPL-3.0; Dependencies: macOS sips, iconutil, hdiutil, otool, install_name_tool, codesign, Homebrew kiwix-tools (optional dylibbundler); Target: macOS 13+ (Apple Silicon / Intel); Security: Loopback-only 127.0.0.1:8088 with --blockexternal.
#==========================================
set -euo pipefail

# Ordnance Knowledge — macOS Standalone .app & .dmg Packager
# Runs on GitHub Actions `macos-latest` runners or local macOS development hosts.
#
# Usage:
#   ./packaging/macos/build_macos.sh [--zim <path/to/ordnance-doctrine-core.zim>] [--out-dir dist] [--version 2026.12]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

ZIM_PATH="${ZIM_PATH:-}"
OUT_DIR="${OUT_DIR:-${REPO_ROOT}/dist}"
APP_VERSION="${APP_VERSION:-2026.12}"
SKIP_BREW_INSTALL="${SKIP_BREW_INSTALL:-0}"
ICON_ONLY="${ICON_ONLY:-0}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --zim)
      ZIM_PATH="$2"
      shift 2
      ;;
    --out-dir)
      OUT_DIR="$2"
      shift 2
      ;;
    --version)
      APP_VERSION="$2"
      shift 2
      ;;
    --skip-brew)
      SKIP_BREW_INSTALL=1
      shift
      ;;
    --icon-only)
      ICON_ONLY=1
      shift
      ;;
    -h|--help)
      echo "Usage: build_macos.sh [--zim <core.zim>] [--out-dir <dist>] [--version <ver>] [--skip-brew] [--icon-only]"
      exit 0
      ;;
    *)
      echo "[build_macos] Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[build_macos] ERROR: This script must run on macOS (Darwin)." >&2
  exit 1
fi

find_icon_source() {
  if [[ -f "${REPO_ROOT}/assets/icon/ordnance-knowledge-icon.png" ]]; then
    printf '%s\n' "${REPO_ROOT}/assets/icon/ordnance-knowledge-icon.png"
    return 0
  fi
  local first_src
  first_src="$(find "${REPO_ROOT}/assets/icon" -maxdepth 1 -type f -iname '*.png' 2>/dev/null | sort | head -n 1 || true)"
  if [[ -n "${first_src}" && -f "${first_src}" ]]; then
    printf '%s\n' "${first_src}"
    return 0
  fi
  if [[ -f "${REPO_ROOT}/packages/ordnance-knowledge/usr/share/icons/hicolor/512x512/apps/ordnance-knowledge.png" ]]; then
    printf '%s\n' "${REPO_ROOT}/packages/ordnance-knowledge/usr/share/icons/hicolor/512x512/apps/ordnance-knowledge.png"
    return 0
  fi
  return 1
}

build_icns() {
  local src_png="$1"
  local dest_icns="$2"
  local work_dir
  work_dir="$(mktemp -d /tmp/ordnance-icns.XXXXXX)"
  local iconset="${work_dir}/AppIcon.iconset"
  mkdir -p "${iconset}"

  sips -s format png -z 16 16     "${src_png}" --out "${iconset}/icon_16x16.png"      >/dev/null
  sips -s format png -z 32 32     "${src_png}" --out "${iconset}/icon_16x16@2x.png"   >/dev/null
  sips -s format png -z 32 32     "${src_png}" --out "${iconset}/icon_32x32.png"      >/dev/null
  sips -s format png -z 64 64     "${src_png}" --out "${iconset}/icon_32x32@2x.png"   >/dev/null
  sips -s format png -z 128 128   "${src_png}" --out "${iconset}/icon_128x128.png"    >/dev/null
  sips -s format png -z 256 256   "${src_png}" --out "${iconset}/icon_128x128@2x.png" >/dev/null
  sips -s format png -z 256 256   "${src_png}" --out "${iconset}/icon_256x256.png"    >/dev/null
  sips -s format png -z 512 512   "${src_png}" --out "${iconset}/icon_256x256@2x.png" >/dev/null
  sips -s format png -z 512 512   "${src_png}" --out "${iconset}/icon_512x512.png"    >/dev/null
  sips -s format png -z 1024 1024 "${src_png}" --out "${iconset}/icon_512x512@2x.png" >/dev/null

  iconutil -c icns "${iconset}" -o "${dest_icns}"
  rm -rf "${work_dir}"
}

ICON_SRC="$(find_icon_source)"
if [[ -z "${ICON_SRC}" || ! -f "${ICON_SRC}" ]]; then
  echo "[build_macos] ERROR: Source icon PNG not found in ${REPO_ROOT}/assets/icon/" >&2
  exit 1
fi

if [[ "${ICON_ONLY}" -eq 1 ]]; then
  mkdir -p "${OUT_DIR}"
  build_icns "${ICON_SRC}" "${OUT_DIR}/AppIcon.icns"
  echo "[build_macos] Built ${OUT_DIR}/AppIcon.icns from ${ICON_SRC}"
  exit 0
fi

# Locate Core ZIM across both knowledge/dist/ and knowledge/build/dist/
if [[ -z "${ZIM_PATH}" ]]; then
  for search_dir in "${REPO_ROOT}/knowledge/dist" "${REPO_ROOT}/knowledge/build/dist"; do
    if [[ -f "${search_dir}/ordnance-doctrine-core.zim" ]]; then
      ZIM_PATH="${search_dir}/ordnance-doctrine-core.zim"
      break
    fi
    found_zim="$(find "${search_dir}" -maxdepth 1 -name 'ordnance-doctrine-core*.zim' 2>/dev/null | sort | head -n 1 || true)"
    if [[ -n "${found_zim}" ]]; then
      ZIM_PATH="${found_zim}"
      break
    fi
  done
fi

if [[ -z "${ZIM_PATH}" || ! -f "${ZIM_PATH}" ]]; then
  echo "[build_macos] ERROR: ordnance-doctrine-core.zim not found. Pass --zim <path>." >&2
  exit 1
fi

# Ensure kiwix-tools is installed
if ! command -v kiwix-serve >/dev/null 2>&1 || ! command -v kiwix-manage >/dev/null 2>&1; then
  if [[ "${SKIP_BREW_INSTALL}" -eq 1 ]]; then
    echo "[build_macos] ERROR: kiwix-serve / kiwix-manage not found and --skip-brew set." >&2
    exit 127
  fi
  echo "[build_macos] Installing kiwix-tools via Homebrew..."
  brew install kiwix-tools
fi

KIWIX_SERVE_BIN="$(command -v kiwix-serve)"
KIWIX_MANAGE_BIN="$(command -v kiwix-manage)"

BUILD_ROOT="$(mktemp -d)"
trap 'rm -rf "${BUILD_ROOT}"' EXIT

APP_NAME="Ordnance Knowledge.app"
APP_DIR="${BUILD_ROOT}/${APP_NAME}"
CONTENTS="${APP_DIR}/Contents"
MACOS_DIR="${CONTENTS}/MacOS"
BIN_DIR="${MACOS_DIR}/bin"
FRAMEWORKS_DIR="${CONTENTS}/Frameworks"
RESOURCES_DIR="${CONTENTS}/Resources"
ZIMS_DIR="${RESOURCES_DIR}/zims"

mkdir -p "${BIN_DIR}" "${FRAMEWORKS_DIR}" "${ZIMS_DIR}" "${OUT_DIR}"

echo "[build_macos] Staging ${APP_NAME}..."
cp -fL "${KIWIX_SERVE_BIN}" "${BIN_DIR}/kiwix-serve"
cp -fL "${KIWIX_MANAGE_BIN}" "${BIN_DIR}/kiwix-manage"
chmod 0755 "${BIN_DIR}/kiwix-serve" "${BIN_DIR}/kiwix-manage"

# Recursively bundle non-system dylibs (Homebrew / MacPorts) using otool + install_name_tool
# so Ordnance Knowledge.app runs 100% standalone offline without Homebrew installed.
bundle_dylibs() {
  local target="$1"
  local loader_prefix="$2" # "@executable_path/../../Frameworks" for bin/* or "@loader_path" for Frameworks/*
  local dep dep_real dep_base dest_lib

  while IFS= read -r dep; do
    [[ -n "${dep}" ]] || continue
    case "${dep}" in
      /System/*|/usr/lib/*|@*)
        continue
        ;;
    esac

    dep_real="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "${dep}" 2>/dev/null || echo "${dep}")"
    if [[ ! -f "${dep_real}" ]]; then
      echo "[build_macos] WARN: Referenced dylib not found on disk: ${dep}" >&2
      continue
    fi
    dep_base="$(basename "${dep}")"
    dest_lib="${FRAMEWORKS_DIR}/${dep_base}"

    if [[ ! -f "${dest_lib}" ]]; then
      cp -fL "${dep_real}" "${dest_lib}"
      chmod 0755 "${dest_lib}"
      install_name_tool -id "@loader_path/${dep_base}" "${dest_lib}"
      bundle_dylibs "${dest_lib}" "@loader_path"
    fi

    install_name_tool -change "${dep}" "${loader_prefix}/${dep_base}" "${target}"
  done < <(otool -L "${target}" | tail -n +2 | awk '{print $1}')
}

if command -v dylibbundler >/dev/null 2>&1; then
  echo "[build_macos] Bundling dylibs with dylibbundler..."
  if command -v dylibbundler >/dev/null 2>&1; then
    dylibbundler -od -b \
  fi
    -x "${BIN_DIR}/kiwix-serve" \
    -x "${BIN_DIR}/kiwix-manage" \
    -d "${FRAMEWORKS_DIR}" \
    -p "@executable_path/../../Frameworks/"
else
  echo "[build_macos] Bundling dylibs recursively via otool + install_name_tool..."
  bundle_dylibs "${BIN_DIR}/kiwix-serve" "@executable_path/../../Frameworks"
  bundle_dylibs "${BIN_DIR}/kiwix-manage" "@executable_path/../../Frameworks"
fi

# Generate AppIcon.icns using sips + iconutil
echo "[build_macos] Generating AppIcon.icns from ${ICON_SRC}..."
build_icns "${ICON_SRC}" "${RESOURCES_DIR}/AppIcon.icns"

# Bundle Tier-0 Core Doctrine ZIM
echo "[build_macos] Bundling Tier-0 Core ZIM: ${ZIM_PATH}"
cp -fL "${ZIM_PATH}" "${ZIMS_DIR}/ordnance-doctrine-core.zim"
chmod 0644 "${ZIMS_DIR}/ordnance-doctrine-core.zim"

# Write Info.plist
cat > "${CONTENTS}/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleDisplayName</key>
  <string>Ordnance Knowledge</string>
  <key>CFBundleExecutable</key>
  <string>ordnance-knowledge-launcher</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon.icns</string>
  <key>CFBundleIdentifier</key>
  <string>io.github.kilodelta8.ordnance-knowledge</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>Ordnance Knowledge</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>${APP_VERSION}</string>
  <key>CFBundleVersion</key>
  <string>${APP_VERSION}</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>LSUIElement</key>
  <false/>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
PLIST

# Write standalone launcher script
cat > "${MACOS_DIR}/ordnance-knowledge-launcher" <<'LAUNCHER'
#!/usr/bin/env bash
#==========================================
# @author: John S. Durham
# @date: 12/10/2026
# @file: ordnance-knowledge-launcher
# @description: Runtime entrypoint for macOS Ordnance Knowledge.app. Atomically indexes bundled Tier-0 ZIM and ~/OrdnanceKnowledge/zims/*.zim into /tmp/ordnance-kiwix-library.xml, starts bundled kiwix-serve on 127.0.0.1:8088 (--blockexternal), and opens the local browser.
# @andMore: License: GPL-3.0; Dependencies: Bundled kiwix-serve/kiwix-manage, macOS open, curl, xmllint; Target: macOS 13+; Security: Loopback-only, zero external telemetry.
#==========================================
set -euo pipefail

APP_MACOS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_CONTENTS_DIR="$(cd "${APP_MACOS_DIR}/.." && pwd)"
BUNDLED_ZIMS_DIR="${APP_CONTENTS_DIR}/Resources/zims"
KIWIX_SERVE="${APP_MACOS_DIR}/bin/kiwix-serve"
KIWIX_MANAGE="${APP_MACOS_DIR}/bin/kiwix-manage"

USER_ZIMS_DIR="${HOME}/OrdnanceKnowledge/zims"
LIBRARY_XML="/tmp/ordnance-kiwix-library.xml"
PID_FILE="/tmp/ordnance-kiwix-serve.pid"
LOG_FILE="/tmp/ordnance-kiwix-serve.log"
URL="http://127.0.0.1:8088"

mkdir -p "${USER_ZIMS_DIR}"
if [[ ! -f "${USER_ZIMS_DIR}/README.txt" ]]; then
  cat > "${USER_ZIMS_DIR}/README.txt" <<'TXT'
Ordnance Knowledge — Additional Offline ZIM Packs
Drop extra .zim files here (e.g., wikimed_en_all_maxi.zim, wikipedia_en_top_nopic.zim,
ifixit_en_all.zim, ordnance-doctrine-pdfs.zim) and relaunch "Ordnance Knowledge.app".
All ZIMs in this folder are automatically indexed alongside the bundled Tier-0 Core ZIM.
TXT
fi

# Atomically build /tmp/ordnance-kiwix-library.xml
TMP_XML="$(mktemp /tmp/ordnance-kiwix-library.xml.tmp.XXXXXX)"
trap 'rm -f "${TMP_XML}"' EXIT

cat > "${TMP_XML}" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<library version="20110515">
</library>
XML

SEEN="|"
add_dir() {
  local dir="$1"
  [[ -d "${dir}" ]] || return 0
  local zim canonical
  while IFS= read -r -d '' zim; do
    canonical="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "${zim}" 2>/dev/null || echo "${zim}")"
    if [[ "${SEEN}" == *"|${canonical}|"* ]]; then
      continue
    fi
    if "${KIWIX_MANAGE}" "${TMP_XML}" add "${zim}" >/dev/null 2>&1; then
      SEEN="${SEEN}${canonical}|"
    fi
  done < <(find -L "${dir}" -maxdepth 2 -type f -name '*.zim' -print0 2>/dev/null | sort -z)
}

add_dir "${BUNDLED_ZIMS_DIR}"
add_dir "${USER_ZIMS_DIR}"

if command -v xmllint >/dev/null 2>&1; then
  xmllint --noout "${TMP_XML}"
fi
mv -f "${TMP_XML}" "${LIBRARY_XML}"
trap - EXIT

# Reuse/reload running kiwix-serve (or an existing listener on 8088), else start a fresh loopback instance
RUNNING=0
if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}" 2>/dev/null || true)"
  if [[ -n "${EXISTING_PID}" ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    kill -HUP "${EXISTING_PID}" 2>/dev/null || true
    RUNNING=1
  fi
fi

if [[ "${RUNNING}" -eq 0 ]] && curl -fsS --noproxy '*' "${URL}/" >/dev/null 2>&1; then
  RUNNING=1
fi

if [[ "${RUNNING}" -eq 0 ]]; then
  nohup "${KIWIX_SERVE}" \
    --address=127.0.0.1 \
    --port=8088 \
    --threads=4 \
    --blockexternal \
    --monitorLibrary \
    --library "${LIBRARY_XML}" \
    >"${LOG_FILE}" 2>&1 &
  echo "$!" > "${PID_FILE}"
fi

# Wait up to 8s for loopback server readiness
for _ in $(seq 1 40); do
  if curl -fsS --noproxy '*' "${URL}/" >/dev/null 2>&1; then
    break
  fi
  sleep 0.2
done

open "${URL}"
LAUNCHER
chmod 0755 "${MACOS_DIR}/ordnance-knowledge-launcher"

# Ad-hoc sign bundled dylibs, binaries, and .app bundle (required on Apple Silicon)
if command -v codesign >/dev/null 2>&1; then
  echo "[build_macos] Ad-hoc signing ${APP_NAME}..."
  find "${FRAMEWORKS_DIR}" -type f -name '*.dylib' -exec codesign --force --sign - {} \; 2>/dev/null || true
  codesign --force --sign - "${BIN_DIR}/kiwix-serve" "${BIN_DIR}/kiwix-manage"
  codesign --force --deep --sign - "${APP_DIR}"
fi

# Package compressed universal tarball
TAR_OUT="${OUT_DIR}/ordnance-knowledge-macos-universal.tar.gz"
tar -C "${BUILD_ROOT}" -czf "${TAR_OUT}" "${APP_NAME}"
echo "[build_macos] Created ${TAR_OUT}"

# Package drag-and-drop DMG via hdiutil
DMG_STAGE="${BUILD_ROOT}/dmg_stage"
mkdir -p "${DMG_STAGE}"
cp -R "${APP_DIR}" "${DMG_STAGE}/${APP_NAME}"
ln -s /Applications "${DMG_STAGE}/Applications"
cat > "${DMG_STAGE}/README.txt" <<'DMG_README'
Ordnance Knowledge — macOS Offline Knowledge Base

1. Drag "Ordnance Knowledge.app" into Applications.
2. Launch "Ordnance Knowledge.app" (opens http://127.0.0.1:8088 locally).
3. Optional: Drop extra ZIM archives (WikiMed, Wikipedia, iFixit, etc.) into:
   ~/OrdnanceKnowledge/zims/
   and relaunch the app to auto-index them.

Security: kiwix-serve binds strictly to 127.0.0.1:8088 with --blockexternal.
DMG_README

DMG_OUT="${OUT_DIR}/ordnance-knowledge-macos.dmg"
rm -f "${DMG_OUT}"
hdiutil create \
  -volname "Ordnance Knowledge" \
  -srcfolder "${DMG_STAGE}" \
  -ov \
  -format UDZO \
  "${DMG_OUT}"

echo "[build_macos] Created ${DMG_OUT} ($(du -h "${DMG_OUT}" | awk '{print $1}'))"
