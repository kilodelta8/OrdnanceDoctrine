/*==========================================
 * @author: John S. Durham
 * @date: 12/09/2026
 * @file: downloads.js
 * @description: Client-side GitHub Releases API loader and Red-Light Night Vision controller for the Ordnance Knowledge GitHub Pages site. Populates direct download URLs, file sizes, and SHA256SUMS/GPG links for ZIM, Linux .deb, and macOS .dmg artifacts with graceful offline/rate-limit fallback.
 * @andMore: License: GPL-3.0; Dependencies: Vanilla browser fetch & localStorage; Target: https://kilodelta8.github.io/OrdnanceDoctrine/ (gracefully skips fetch on file:// previews).
 *==========================================*/
(function () {
  "use strict";

  var REPO_OWNER = "kilodelta8";
  var REPO_NAME = "OrdnanceDoctrine";
  var API_URL = "https://api.github.com/repos/" + REPO_OWNER + "/" + REPO_NAME + "/releases/latest";
  var FALLBACK_URL = "https://github.com/" + REPO_OWNER + "/" + REPO_NAME + "/releases/latest";

  /** @brief Shorthand wrapper around document.querySelector. */
  function qs(sel) {
    return document.querySelector(sel);
  }

  /**
   * @brief Format raw byte count into human-readable units (B/KB/MB/GB).
   * @param {number} bytes Asset size in bytes returned by GitHub API.
   * @returns {string} Formatted file size string.
   */
  function formatBytes(bytes) {
    if (typeof bytes !== "number" || !isFinite(bytes) || bytes <= 0) {
      return "See release";
    }
    var units = ["B", "KB", "MB", "GB"];
    var idx = 0;
    var val = bytes;
    while (val >= 1024 && idx < units.length - 1) {
      val /= 1024;
      idx += 1;
    }
    return (idx === 0 ? val.toFixed(0) : val.toFixed(1)) + " " + units[idx];
  }

  function initRedLightToggle() {
    var btn = qs("#toggle-redlight");
    if (!btn) {
      return;
    }
    try {
      if (window.localStorage.getItem("ordnance_docs_theme") === "red") {
        document.documentElement.setAttribute("data-theme", "red");
      }
    } catch (_) {}

    function sync() {
      var isRed = document.documentElement.getAttribute("data-theme") === "red";
      btn.textContent = isRed ? "Red-Light NV: ON" : "Red-Light NV: OFF";
      btn.setAttribute("aria-pressed", isRed ? "true" : "false");
    }

    sync();
    btn.addEventListener("click", function () {
      var isRed = document.documentElement.getAttribute("data-theme") === "red";
      if (isRed) {
        document.documentElement.removeAttribute("data-theme");
        try {
          window.localStorage.removeItem("ordnance_docs_theme");
        } catch (_) {}
      } else {
        document.documentElement.setAttribute("data-theme", "red");
        try {
          window.localStorage.setItem("ordnance_docs_theme", "red");
        } catch (_) {}
      }
      sync();
    });
  }

  function applyAsset(prefix, asset, fallbackHref) {
    var linkEl = qs("#dl-" + prefix + "-link");
    var fileEl = qs("#dl-" + prefix + "-file");
    var sizeEl = qs("#dl-" + prefix + "-size");

    if (asset && asset.browser_download_url) {
      if (linkEl) {
        linkEl.href = asset.browser_download_url;
      }
      if (fileEl) {
        fileEl.textContent = asset.name;
      }
      if (sizeEl) {
        sizeEl.textContent = formatBytes(asset.size);
      }
    } else {
      if (linkEl) {
        linkEl.href = fallbackHref;
      }
      if (sizeEl) {
        sizeEl.textContent = "Latest release";
      }
    }
  }

  function findAsset(assets, patterns) {
    for (var i = 0; i < patterns.length; i += 1) {
      var rx = patterns[i];
      for (var j = 0; j < assets.length; j += 1) {
        if (rx.test(assets[j].name)) {
          return assets[j];
        }
      }
    }
    return null;
  }

  function loadLatestRelease() {
    var tagEl = qs("#release-tag");
    var shaLink = qs("#dl-sha256-link");
    var ascLink = qs("#dl-gpg-link");

    // Cleanly skip remote fetch on local file:// previews
    if (window.location.protocol === "file:" || typeof window.fetch !== "function") {
      if (tagEl) {
        tagEl.textContent = "Offline preview — download links point to GitHub Releases";
      }
      return;
    }

    window
      .fetch(API_URL, { headers: { Accept: "application/vnd.github+json" } })
      .then(function (resp) {
        if (!resp.ok) {
          throw new Error("HTTP " + resp.status);
        }
        return resp.json();
      })
      .then(function (release) {
        var tag = release.tag_name || "latest";
        var pubDate = release.published_at ? release.published_at.slice(0, 10) : "";
        var releaseHtml = release.html_url || FALLBACK_URL;
        var assets = Array.isArray(release.assets) ? release.assets : [];

        if (tagEl) {
          tagEl.textContent = "Latest Release: " + tag + (pubDate ? " (" + pubDate + ")" : "");
        }

        var zimAsset = findAsset(assets, [
          /^ordnance-doctrine-core\.zim$/i,
          /^ordnance-doctrine-core_.*\.zim$/i
        ]);
        var debAsset = findAsset(assets, [/^ordnance-knowledge_.*\.deb$/i]);
        var dmgAsset = findAsset(assets, [
          /^ordnance-knowledge-macos\.dmg$/i,
          /^ordnance-knowledge-macos.*\.tar\.gz$/i
        ]);
        var shaAsset = findAsset(assets, [/^SHA256SUMS$/i]);
        var ascAsset = findAsset(assets, [/^SHA256SUMS\.asc$/i]);

        applyAsset("zim", zimAsset, releaseHtml);
        applyAsset("deb", debAsset, releaseHtml);
        applyAsset("macos", dmgAsset, releaseHtml);

        if (shaLink) {
          shaLink.href = shaAsset ? shaAsset.browser_download_url : releaseHtml;
        }
        if (ascLink) {
          if (ascAsset) {
            ascLink.href = ascAsset.browser_download_url;
            ascLink.hidden = false;
          } else {
            ascLink.href = releaseHtml;
          }
        }
      })
      .catch(function () {
        if (tagEl) {
          tagEl.textContent = "GitHub Releases (direct links via /releases/latest)";
        }
        applyAsset("zim", null, FALLBACK_URL);
        applyAsset("deb", null, FALLBACK_URL);
        applyAsset("macos", null, FALLBACK_URL);
        if (shaLink) {
          shaLink.href = FALLBACK_URL;
        }
      });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initRedLightToggle();
    loadLatestRelease();
  });
})();
