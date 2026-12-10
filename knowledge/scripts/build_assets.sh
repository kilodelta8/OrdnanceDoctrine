#!/usr/bin/env bash
#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: build_assets.sh
# @description: Idempotent branding asset conversion and optimization pipeline converting source icon/logo PNGs into ZIM favicons (exact 48x48 RGBA), web logos (1x/2x/WebP), Linux hicolor app icons (16..512), Control Center logo, and GitHub Pages imagery.
# @andMore: License: GPL-3.0; Dependencies: Python Pillow or pycairo or ImageMagick, optional pngquant/optipng/cwebp; Target: arm64/x86_64/macOS; Invoked via `make -C knowledge assets`.
#==========================================
set -euo pipefail

# OrdnanceOS Offline Knowledge Base — Idempotent Branding Asset Pipeline
# Converts source icon (./assets/icon/) and logo (./assets/logo/) into:
#   1. ZIM catalog favicon (exact 48x48 RGBA) + web UI icons (32x32, 180x180)
#   2. Web header logos (48px height, 96px @2x retina, and .webp when encoder available)
#   3. Linux hicolor icon theme sizes (16, 24, 32, 48, 64, 128, 256, 512)
#   4. Control Center full-res logo (/usr/share/ordnance/static/ordnance-knowledge-logo.png)
#
# Backends supported automatically (in priority order):
#   - Python Pillow (PIL)
#   - Python pycairo (macOS / Linux fallback)
#   - ImageMagick (magick / convert)
# Optional optimizers: pngquant, optipng, cwebp

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KNOWLEDGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${KNOWLEDGE_DIR}/.." && pwd)"

# Locate source icon & logo (prefer canonical names, fall back to first PNG in dir)
find_source_png() {
  local dir="$1"
  local preferred="$2"
  if [[ -f "${dir}/${preferred}" ]]; then
    printf '%s\n' "${dir}/${preferred}"
    return 0
  fi
  local first
  first="$(find "${dir}" -maxdepth 1 -type f -iname '*.png' 2>/dev/null | sort | head -n 1 || true)"
  if [[ -n "${first}" && -f "${first}" ]]; then
    printf '%s\n' "${first}"
    return 0
  fi
  return 1
}

ICON_SRC="${ORDNANCE_ICON_SRC:-$(find_source_png "${REPO_ROOT}/assets/icon" "ordnance-knowledge-icon.png" || true)}"
LOGO_SRC="${ORDNANCE_LOGO_SRC:-$(find_source_png "${REPO_ROOT}/assets/logo" "ordnance-knowledge-logo.png" || true)}"

if [[ -z "${ICON_SRC}" || ! -f "${ICON_SRC}" ]]; then
  echo "[build_assets] ERROR: Source icon PNG not found in ${REPO_ROOT}/assets/icon/" >&2
  exit 1
fi
if [[ -z "${LOGO_SRC}" || ! -f "${LOGO_SRC}" ]]; then
  echo "[build_assets] ERROR: Source logo PNG not found in ${REPO_ROOT}/assets/logo/" >&2
  exit 1
fi

STATIC_ICONS_DIR="${KNOWLEDGE_DIR}/static/icons"
STATIC_IMG_DIR="${KNOWLEDGE_DIR}/static/img"
PKG_ROOT="${REPO_ROOT}/packages/ordnance-knowledge"
PKG_HICOLOR_DIR="${PKG_ROOT}/usr/share/icons/hicolor"
PKG_STATIC_DIR="${PKG_ROOT}/usr/share/ordnance/static"

mkdir -p "${STATIC_ICONS_DIR}" "${STATIC_IMG_DIR}" "${PKG_STATIC_DIR}"
for sz in 16 24 32 48 64 128 256 512; do
  mkdir -p "${PKG_HICOLOR_DIR}/${sz}x${sz}/apps"
done

# Pick best Python binary with Pillow or cairo available
pick_python() {
  local candidates=("${PYTHON:-}" "python3" "/usr/local/bin/python3.13" "/usr/local/bin/python3" "/opt/homebrew/bin/python3")
  local py
  for py in "${candidates[@]}"; do
    [[ -n "${py}" ]] || continue
    if command -v "${py}" >/dev/null 2>&1 && "${py}" -c "import PIL" >/dev/null 2>&1; then
      printf 'pillow:%s\n' "${py}"
      return 0
    fi
  done
  for py in "${candidates[@]}"; do
    [[ -n "${py}" ]] || continue
    if command -v "${py}" >/dev/null 2>&1 && "${py}" -c "import cairo" >/dev/null 2>&1; then
      printf 'cairo:%s\n' "${py}"
      return 0
    fi
  done
  if command -v magick >/dev/null 2>&1; then
    printf 'magick:magick\n'
    return 0
  fi
  if command -v convert >/dev/null 2>&1; then
    printf 'convert:convert\n'
    return 0
  fi
  return 1
}

BACKEND_SPEC="$(pick_python || true)"
if [[ -z "${BACKEND_SPEC}" ]]; then
  echo "[build_assets] ERROR: No supported image processor found (install Python Pillow, pycairo, or ImageMagick)." >&2
  exit 127
fi

BACKEND="${BACKEND_SPEC%%:*}"
BIN="${BACKEND_SPEC#*:}"
echo "[build_assets] Icon source: ${ICON_SRC}"
echo "[build_assets] Logo source: ${LOGO_SRC}"
echo "[build_assets] Using backend: ${BACKEND} (${BIN})"

if [[ "${BACKEND}" == "pillow" ]]; then
  "${BIN}" - "${ICON_SRC}" "${LOGO_SRC}" "${STATIC_ICONS_DIR}" "${STATIC_IMG_DIR}" "${PKG_HICOLOR_DIR}" "${PKG_STATIC_DIR}" <<'PY'
import sys
from collections import deque
from pathlib import Path
from PIL import Image

icon_src, logo_src = Path(sys.argv[1]), Path(sys.argv[2])
static_icons, static_img = Path(sys.argv[3]), Path(sys.argv[4])
pkg_hicolor, pkg_static = Path(sys.argv[5]), Path(sys.argv[6])


def ensure_transparent_bg(img: Image.Image, tolerance: int = 18) -> Image.Image:
    """Retain alpha transparency; strip accidental uniform solid corner background if opaque."""
    img = img.convert("RGBA")
    px = img.load()
    w, h = img.size
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    if any(c[3] < 240 for c in corners):
        return img
    # All 4 corners opaque; check if they share a near-identical solid background color
    ref = corners[0]
    if not all(sum(abs(c[i] - ref[i]) for i in range(3)) <= tolerance * 3 for c in corners):
        return img
    visited = bytearray(w * h)
    q = deque([(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)])
    for x, y in q:
        visited[y * w + x] = 1
    while q:
        x, y = q.popleft()
        r, g, b, a = px[x, y]
        if abs(r - ref[0]) + abs(g - ref[1]) + abs(b - ref[2]) <= tolerance * 3:
            px[x, y] = (0, 0, 0, 0)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                    visited[ny * w + nx] = 1
                    q.append((nx, ny))
    return img


def trim_alpha(img: Image.Image, alpha_threshold: int = 8) -> Image.Image:
    alpha = img.getchannel("A").point(lambda v: 255 if v > alpha_threshold else 0)
    bbox = alpha.getbbox()
    return img.crop(bbox) if bbox else img


def fit_square_canvas(img: Image.Image, margin_ratio: float = 0.04) -> Image.Image:
    side = max(img.width, img.height)
    pad = int(round(side * margin_ratio))
    canvas_side = side + 2 * pad
    canvas = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
    canvas.paste(img, ((canvas_side - img.width) // 2, (canvas_side - img.height) // 2), img)
    return canvas


# 1. Process Icon (transparent, trimmed, 1:1 square canvas)
icon_clean = fit_square_canvas(trim_alpha(ensure_transparent_bg(Image.open(icon_src))))

icon_clean.resize((48, 48), Image.Resampling.LANCZOS).save(static_icons / "favicon-48.png", "PNG", optimize=True)
icon_clean.resize((32, 32), Image.Resampling.LANCZOS).save(static_icons / "favicon-32.png", "PNG", optimize=True)
icon_clean.resize((180, 180), Image.Resampling.LANCZOS).save(static_icons / "apple-touch-icon.png", "PNG", optimize=True)

for sz in (16, 24, 32, 48, 64, 128, 256, 512):
    out = pkg_hicolor / f"{sz}x{sz}" / "apps" / "ordnance-knowledge.png"
    icon_clean.resize((sz, sz), Image.Resampling.LANCZOS).save(out, "PNG", optimize=True)

# 2. Process Logo (transparent, trimmed, 48px + 96px @2x + WebP + full-res Control Center copy)
logo_clean = trim_alpha(ensure_transparent_bg(Image.open(logo_src)))
logo_clean.save(pkg_static / "ordnance-knowledge-logo.png", "PNG", optimize=True)

w48 = max(1, int(round(logo_clean.width * (48.0 / logo_clean.height))))
w96 = max(1, int(round(logo_clean.width * (96.0 / logo_clean.height))))
logo_48 = logo_clean.resize((w48, 48), Image.Resampling.LANCZOS)
logo_96 = logo_clean.resize((w96, 96), Image.Resampling.LANCZOS)
logo_48.save(static_img / "ordnance-knowledge-logo.png", "PNG", optimize=True)
logo_96.save(static_img / "ordnance-knowledge-logo@2x.png", "PNG", optimize=True)
try:
    logo_96.save(static_img / "ordnance-knowledge-logo.webp", "WEBP", lossless=True, quality=95)
    print(f"[build_assets] Generated WebP logo ({w96}x96)")
except Exception as exc:
    print(f"[build_assets] WARN: Pillow WebP save skipped: {exc}", file=sys.stderr)

print(f"[build_assets] Pillow generated all icons & logos (48px logo={w48}x48, @2x={w96}x96).")
PY

elif [[ "${BACKEND}" == "cairo" ]]; then
  "${BIN}" - "${ICON_SRC}" "${LOGO_SRC}" "${STATIC_ICONS_DIR}" "${STATIC_IMG_DIR}" "${PKG_HICOLOR_DIR}" "${PKG_STATIC_DIR}" <<'PY'
import sys
from collections import deque
from pathlib import Path
import cairo

icon_src, logo_src = Path(sys.argv[1]), Path(sys.argv[2])
static_icons, static_img = Path(sys.argv[3]), Path(sys.argv[4])
pkg_hicolor, pkg_static = Path(sys.argv[5]), Path(sys.argv[6])


def strip_solid_bg_if_opaque(surf: cairo.ImageSurface, tol: int = 18) -> cairo.ImageSurface:
    """Preserve existing alpha; if all 4 corners are opaque & uniform, flood-fill to transparent."""
    surf.flush()
    w, h, stride = surf.get_width(), surf.get_height(), surf.get_stride()
    buf = surf.get_data()

    def get_px(x: int, y: int) -> tuple[int, int, int, int]:
        off = y * stride + x * 4
        return (buf[off], buf[off + 1], buf[off + 2], buf[off + 3])

    corners = [get_px(0, 0), get_px(w - 1, 0), get_px(0, h - 1), get_px(w - 1, h - 1)]
    if any(c[3] < 240 for c in corners):
        return surf
    ref = corners[0]
    if not all(sum(abs(c[i] - ref[i]) for i in range(3)) <= tol * 3 for c in corners):
        return surf

    visited = bytearray(w * h)
    q = deque([(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)])
    for x, y in q:
        visited[y * w + x] = 1
    while q:
        x, y = q.popleft()
        off = y * stride + x * 4
        if abs(buf[off] - ref[0]) + abs(buf[off + 1] - ref[1]) + abs(buf[off + 2] - ref[2]) <= tol * 3:
            buf[off : off + 4] = b"\x00\x00\x00\x00"
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                    visited[ny * w + nx] = 1
                    q.append((nx, ny))
    surf.mark_dirty()
    return surf


def alpha_bbox(surf: cairo.ImageSurface, threshold: int = 8) -> tuple[int, int, int, int]:
    surf.flush()
    w, h, stride = surf.get_width(), surf.get_height(), surf.get_stride()
    raw = bytes(surf.get_data())
    minx, miny, maxx, maxy = w, h, -1, -1
    for y in range(h):
        row_off = y * stride
        # Fast scan of alpha byte (index 3 of each BGRA pixel)
        alphas = raw[row_off + 3 : row_off + w * 4 : 4]
        if max(alphas) <= threshold:
            continue
        if y < miny:
            miny = y
        maxy = y
        for x, a in enumerate(alphas):
            if a > threshold:
                if x < minx:
                    minx = x
                break
        for x in range(w - 1, maxx, -1):
            if alphas[x] > threshold:
                maxx = x
                break
    if maxx < minx or maxy < miny:
        return (0, 0, w, h)
    return (minx, miny, maxx + 1, maxy + 1)


def crop_surface(surf: cairo.ImageSurface, box: tuple[int, int, int, int]) -> cairo.ImageSurface:
    x0, y0, x1, y1 = box
    cw, ch = x1 - x0, y1 - y0
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, cw, ch)
    ctx = cairo.Context(out)
    ctx.set_source_surface(surf, -x0, -y0)
    ctx.paint()
    return out


def pad_square(surf: cairo.ImageSurface, margin_ratio: float = 0.04) -> cairo.ImageSurface:
    w, h = surf.get_width(), surf.get_height()
    side = max(w, h)
    pad = int(round(side * margin_ratio))
    total = side + 2 * pad
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, total, total)
    ctx = cairo.Context(out)
    ctx.set_source_surface(surf, (total - w) // 2, (total - h) // 2)
    ctx.paint()
    return out


def scale_surface(surf: cairo.ImageSurface, tw: int, th: int) -> cairo.ImageSurface:
    # Multi-step progressive 2x downsampling prevents aliasing artifacts on small 16/24/32/48 icons
    cur = surf
    while cur.get_width() > tw * 2 and cur.get_height() > th * 2:
        nw = max(tw, cur.get_width() // 2)
        nh = max(th, cur.get_height() // 2)
        nxt = cairo.ImageSurface(cairo.FORMAT_ARGB32, nw, nh)
        ctx = cairo.Context(nxt)
        ctx.scale(nw / cur.get_width(), nh / cur.get_height())
        pat = cairo.SurfacePattern(cur)
        pat.set_filter(cairo.FILTER_BEST)
        ctx.set_source(pat)
        ctx.paint()
        cur = nxt

    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, tw, th)
    ctx = cairo.Context(out)
    ctx.scale(tw / cur.get_width(), th / cur.get_height())
    pat = cairo.SurfacePattern(cur)
    pat.set_filter(cairo.FILTER_BEST)
    ctx.set_source(pat)
    ctx.paint()
    return out


# 1. Process Icon
icon_raw = strip_solid_bg_if_opaque(cairo.ImageSurface.create_from_png(str(icon_src)))
icon_trimmed = crop_surface(icon_raw, alpha_bbox(icon_raw))
icon_sq = pad_square(icon_trimmed, margin_ratio=0.04)

scale_surface(icon_sq, 48, 48).write_to_png(str(static_icons / "favicon-48.png"))
scale_surface(icon_sq, 32, 32).write_to_png(str(static_icons / "favicon-32.png"))
scale_surface(icon_sq, 180, 180).write_to_png(str(static_icons / "apple-touch-icon.png"))

for sz in (16, 24, 32, 48, 64, 128, 256, 512):
    out = pkg_hicolor / f"{sz}x{sz}" / "apps" / "ordnance-knowledge.png"
    scale_surface(icon_sq, sz, sz).write_to_png(str(out))

# 2. Process Logo
logo_raw = strip_solid_bg_if_opaque(cairo.ImageSurface.create_from_png(str(logo_src)))
logo_trimmed = crop_surface(logo_raw, alpha_bbox(logo_raw))
logo_trimmed.write_to_png(str(pkg_static / "ordnance-knowledge-logo.png"))

lw, lh = logo_trimmed.get_width(), logo_trimmed.get_height()
w48 = max(1, int(round(lw * (48.0 / lh))))
w96 = max(1, int(round(lw * (96.0 / lh))))
scale_surface(logo_trimmed, w48, 48).write_to_png(str(static_img / "ordnance-knowledge-logo.png"))
scale_surface(logo_trimmed, w96, 96).write_to_png(str(static_img / "ordnance-knowledge-logo@2x.png"))

print(f"[build_assets] Cairo generated all icons & logos (48px logo={w48}x48, @2x={w96}x96).")
PY

else
  # ImageMagick backend (magick or convert)
  TMP_DIR="$(mktemp -d)"
  trap 'rm -rf "${TMP_DIR}"' EXIT
  "${BIN}" "${ICON_SRC}" -alpha on -trim +repage -background none -gravity center \
    -extent '%[fx:max(w,h)*1.08]x%[fx:max(w,h)*1.08]' "${TMP_DIR}/icon_clean.png"
  "${BIN}" "${LOGO_SRC}" -alpha on -trim +repage "${TMP_DIR}/logo_clean.png"

  "${BIN}" "${TMP_DIR}/icon_clean.png" -resize 48x48! PNG32:"${STATIC_ICONS_DIR}/favicon-48.png"
  "${BIN}" "${TMP_DIR}/icon_clean.png" -resize 32x32! PNG32:"${STATIC_ICONS_DIR}/favicon-32.png"
  "${BIN}" "${TMP_DIR}/icon_clean.png" -resize 180x180! PNG32:"${STATIC_ICONS_DIR}/apple-touch-icon.png"

  for sz in 16 24 32 48 64 128 256 512; do
    "${BIN}" "${TMP_DIR}/icon_clean.png" -resize "${sz}x${sz}!" \
      PNG32:"${PKG_HICOLOR_DIR}/${sz}x${sz}/apps/ordnance-knowledge.png"
  done

  cp -f "${TMP_DIR}/logo_clean.png" "${PKG_STATIC_DIR}/ordnance-knowledge-logo.png"
  "${BIN}" "${TMP_DIR}/logo_clean.png" -resize x48 PNG32:"${STATIC_IMG_DIR}/ordnance-knowledge-logo.png"
  "${BIN}" "${TMP_DIR}/logo_clean.png" -resize x96 PNG32:"${STATIC_IMG_DIR}/ordnance-knowledge-logo@2x.png"
  "${BIN}" "${TMP_DIR}/logo_clean.png" -resize x96 -define webp:lossless=true "${STATIC_IMG_DIR}/ordnance-knowledge-logo.webp" || true
fi

# Generate WebP logo via cwebp or ImageMagick if not yet created by Pillow
if [[ ! -f "${STATIC_IMG_DIR}/ordnance-knowledge-logo.webp" ]]; then
  if command -v cwebp >/dev/null 2>&1; then
    cwebp -quiet -lossless "${STATIC_IMG_DIR}/ordnance-knowledge-logo@2x.png" -o "${STATIC_IMG_DIR}/ordnance-knowledge-logo.webp"
    echo "[build_assets] Generated WebP logo via cwebp."
  elif command -v magick >/dev/null 2>&1; then
    magick "${STATIC_IMG_DIR}/ordnance-knowledge-logo@2x.png" -define webp:lossless=true "${STATIC_IMG_DIR}/ordnance-knowledge-logo.webp"
    echo "[build_assets] Generated WebP logo via magick."
  elif command -v convert >/dev/null 2>&1; then
    convert "${STATIC_IMG_DIR}/ordnance-knowledge-logo@2x.png" -define webp:lossless=true "${STATIC_IMG_DIR}/ordnance-knowledge-logo.webp"
    echo "[build_assets] Generated WebP logo via convert."
  else
    echo "[build_assets] NOTE: No WebP encoder (Pillow/cwebp/ImageMagick) installed locally; PNG + @2x generated (WebP will build in CI)."
  fi
fi

# Optional lossless/near-lossless PNG optimization when pngquant or optipng are present
PNG_TARGETS=(
  "${STATIC_ICONS_DIR}/favicon-48.png"
  "${STATIC_ICONS_DIR}/favicon-32.png"
  "${STATIC_ICONS_DIR}/apple-touch-icon.png"
  "${STATIC_IMG_DIR}/ordnance-knowledge-logo.png"
  "${STATIC_IMG_DIR}/ordnance-knowledge-logo@2x.png"
  "${PKG_STATIC_DIR}/ordnance-knowledge-logo.png"
)
for sz in 16 24 32 48 64 128 256 512; do
  PNG_TARGETS+=("${PKG_HICOLOR_DIR}/${sz}x${sz}/apps/ordnance-knowledge.png")
done

if command -v pngquant >/dev/null 2>&1; then
  for f in "${PNG_TARGETS[@]}"; do
    # Skip favicon-48.png for pngquant so it stays strict 32-bit RGBA PNG for zimwriterfs
    [[ "$(basename "${f}")" == "favicon-48.png" ]] && continue
    pngquant --force --ext .png --quality=80-98 --skip-if-larger "${f}" >/dev/null 2>&1 || true
  done
  echo "[build_assets] Applied pngquant optimization."
fi

if command -v optipng >/dev/null 2>&1; then
  optipng -quiet -o2 "${PNG_TARGETS[@]}" >/dev/null 2>&1 || true
  echo "[build_assets] Applied optipng optimization."
fi

# Sanity check exact 48x48 RGBA favicon requirement
if command -v file >/dev/null 2>&1; then
  FAV_INFO="$(file "${STATIC_ICONS_DIR}/favicon-48.png")"
  echo "[build_assets] Favicon check: ${FAV_INFO}"
  if [[ "${FAV_INFO}" != *"48 x 48"* ]]; then
    echo "[build_assets] ERROR: favicon-48.png is not 48 x 48!" >&2
    exit 1
  fi
fi

# Sync GitHub Pages branding images if docs/ directory exists
DOCS_IMG_DIR="${REPO_ROOT}/docs/assets/img"
if [[ -d "${REPO_ROOT}/docs" ]]; then
  mkdir -p "${DOCS_IMG_DIR}"
  cp -f "${PKG_STATIC_DIR}/ordnance-knowledge-logo.png" "${DOCS_IMG_DIR}/ordnance-knowledge-logo.png"
  cp -f "${PKG_HICOLOR_DIR}/512x512/apps/ordnance-knowledge.png" "${DOCS_IMG_DIR}/ordnance-knowledge-icon.png"
fi

echo "[build_assets] Complete."
