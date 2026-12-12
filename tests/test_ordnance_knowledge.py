#!/usr/bin/env python3
'''
@file test_ordnance_knowledge.py
@author John S. Durham
@date 2026-12-10
@description Unit and integration test suite covering Ordnancefile schema validation, OrdnanceBus search/EMCON/Red-Light hooks, ordnance-packs CLI, atomic ordnance-kiwix-reindex resilience, zero-URL-leak checks, branding PNGs, .desktop spec validation, ZIM metadata limits, mirror fallback, and workflow YAML schema.
@andMore License: GPL-3.0. Usage: python3 -m unittest discover -s tests -v.
'''

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "ordnance-control-center"))
sys.path.insert(0, str(REPO_ROOT / "ordnanced" / "python"))

from knowledge_backend import KnowledgeInventoryService  # noqa: E402
from ordnance_knowledge_bus import OrdnanceKnowledgeBus  # noqa: E402
from ordnancefile.schema import OrdnancefileError, load_ordnancefile, validate_ordnancefile  # noqa: E402


class TestOrdnancefileSchema(unittest.TestCase):
    def test_example_ordnancefile_valid(self):
        cfg = load_ordnancefile(REPO_ROOT / "Ordnancefile.example")
        self.assertEqual(cfg.knowledge.dns_alias, "wiki.ordnance.local")
        self.assertEqual(cfg.knowledge.bind_address, "127.0.0.1")
        self.assertEqual(cfg.knowledge.bind_port, 8088)
        self.assertIn("wikimed_en_all_maxi", cfg.knowledge.packs.tier1)
        self.assertIn("wikipedia_en_all_maxi", cfg.knowledge.packs.tier2)

    def test_rejects_non_loopback_bind(self):
        with self.assertRaises(OrdnancefileError):
            validate_ordnancefile({"knowledge": {"bind_address": "0.0.0.0"}})

    def test_rejects_opsec_overlap(self):
        with self.assertRaises(OrdnancefileError):
            validate_ordnancefile({"knowledge": {"opsec_local_dir": "/data/kiwix/private"}})

    def test_rejects_non_rootfs_tier0(self):
        with self.assertRaises(OrdnancefileError):
            validate_ordnancefile({"knowledge": {"tier0_core": "/data/kiwix/core.zim"}})

    def test_rejects_duplicate_tier1_tier2_pack(self):
        with self.assertRaises(OrdnancefileError):
            validate_ordnancefile(
                {"knowledge": {"packs": {"tier1": ["wikimed_en_all_maxi"], "tier2": ["wikimed_en_all_maxi"]}}}
            )


class TestOrdnanceKnowledgeBus(unittest.TestCase):
    def test_search_and_emcon_redlight_hooks(self):
        def fake_kiwix_get(url: str, _timeout: float) -> bytes:
            if "/search?" in url:
                return (
                    "<html><body><ul>"
                    '<li><a href="/content/ordnance-doctrine-core/ics-forms.html">ICS 205 Radio Plan</a>'
                    "<cite>Fillable ICS 205 Incident Radio Communications Plan</cite></li>"
                    '<li><a href="/content/ordnance-doctrine-core/manuals/auxcomm-fog-checklist.html">AUXCOMM FOG</a>'
                    "<cite>COML integration and ICS 205 workflow</cite></li>"
                    "</ul></body></html>"
                ).encode("utf-8")
            if "/catalog/v2/entries" in url:
                return (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<feed xmlns="http://www.w3.org/2005/Atom">'
                    "<entry><id>urn:uuid:ordnance-core</id>"
                    "<title>OrdnanceOS Tactical &amp; Civil Defense Doctrine</title>"
                    "<name>ordnance-doctrine-core</name>"
                    "<language>eng</language>"
                    "<summary>Offline civil defense and ICS doctrine</summary></entry>"
                    "</feed>"
                ).encode("utf-8")
            raise OSError(f"Unexpected URL: {url}")

        with tempfile.TemporaryDirectory() as td:
            reloads = []
            bus = OrdnanceKnowledgeBus(
                kiwix_base_url="http://127.0.0.1:8088",
                run_dir=Path(td),
                nginx_reloader=lambda: (reloads.append(True), True)[1],
                http_getter=fake_kiwix_get,
            )
            resp = bus.dispatch({"method": "knowledge.search", "query": "ICS 205", "limit": 5})
            self.assertTrue(resp["ok"], resp)
            self.assertEqual(resp["total_returned"], 2)
            self.assertEqual(resp["catalog_books"], 1)
            self.assertEqual(resp["results"][0]["book"], "ordnance-doctrine-core")

            emcon_res = bus.dispatch({"method": "emcon.set", "mode": "EMCON-SILENT"})
            self.assertTrue(emcon_res["ok"])
            emcon_txt = (Path(td) / "emcon-wiki.conf").read_text(encoding="utf-8")
            self.assertIn("deny all;", emcon_txt)
            self.assertIn("allow 127.0.0.1;", emcon_txt)

            red_res = bus.dispatch({"method": "theme.redlight.set", "enabled": True})
            self.assertTrue(red_res["ok"])
            red_txt = (Path(td) / "theme-wiki.conf").read_text(encoding="utf-8")
            self.assertIn('sub_filter \'<html\' \'<html data-theme="red"\';', red_txt)
            self.assertIn("/_ordnance/redlight.css", red_txt)
            self.assertEqual(len(reloads), 2)


class TestControlCenterAndPacks(unittest.TestCase):
    def test_inventory_sha256_and_quick_launch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            t0, t1, t2, usb = root / "t0", root / "t1", root / "t2", root / "usb"
            for d in (t0, t1, t2, usb):
                d.mkdir()

            core_zim = t0 / "ordnance-doctrine-core.zim"
            core_zim.write_bytes(b"ZIM-CORE-DATA")
            core_sha = hashlib.sha256(b"ZIM-CORE-DATA").hexdigest()
            (t0 / "SHA256SUMS").write_text(f"{core_sha}  ordnance-doctrine-core.zim\n", encoding="utf-8")

            wikimed = t1 / "wikimed_en_all_maxi_2026-12.zim"
            wikimed.write_bytes(b"ZIM-WIKIMED-DATA")

            svc = KnowledgeInventoryService(tier0_dir=t0, tier1_dir=t1, tier2_dir=t2, usb_dir=usb)
            inv = svc.list_inventory(compute_sha256=True)
            self.assertEqual(len(inv), 2)
            self.assertEqual(inv[0].sha256_status, "VERIFIED")
            self.assertEqual(inv[0].tier, "tier0")

            actions = {a.id: a for a in svc.quick_launch_actions(inv)}
            self.assertTrue(actions["ics-forms"].available)
            self.assertTrue(actions["auxcomm-fog"].available)
            self.assertTrue(actions["hf-cw-eam"].available)
            self.assertTrue(actions["wikimed"].available)
            for act in actions.values():
                self.assertTrue(act.url.startswith("http://127.0.0.1:8088/"))

    def test_ordnance_packs_install_and_verify(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            t0, t1, t2, usb = root / "t0", root / "t1", root / "t2", root / "usb"
            t0.mkdir()
            src_zim = root / "ifixit_en_all.zim"
            src_zim.write_bytes(b"ZIM-IFIXIT-PAYLOAD")
            expected_sha = hashlib.sha256(b"ZIM-IFIXIT-PAYLOAD").hexdigest()

            cmd_base = [
                sys.executable,
                str(REPO_ROOT / "tools" / "ordnance-packs"),
                "--ordnancefile",
                str(REPO_ROOT / "Ordnancefile.example"),
                "--tier0-dir",
                str(t0),
                "--tier1-dir",
                str(t1),
                "--tier2-dir",
                str(t2),
                "--usb-dir",
                str(usb),
            ]
            # Bad checksum must fail
            bad = subprocess.run(
                [*cmd_base, "install", str(src_zim), "--tier", "tier1", "--sha256", "0" * 64, "--no-reindex"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad.returncode, 0)

            # Good checksum must succeed and verify cleanly
            good = subprocess.run(
                [*cmd_base, "install", str(src_zim), "--tier", "tier1", "--sha256", expected_sha, "--no-reindex"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(good.returncode, 0, good.stderr)
            ver = subprocess.run([*cmd_base, "verify"], capture_output=True, text=True)
            self.assertEqual(ver.returncode, 0, ver.stderr)
            self.assertIn("VERIFIED", ver.stdout)


class TestAtomicReindexResilience(unittest.TestCase):
    def test_tier0_survives_missing_data_and_deduplicates_nomad_symlinks(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            t0, t1, run = root / "tier0", root / "tier1", root / "run"
            t0.mkdir()
            t1.mkdir()
            core = t0 / "ordnance-doctrine-core.zim"
            core.write_bytes(b"ZIM-CORE")
            # Symlink duplicate in Tier 1 (simulating NOMAD bind/symlink overlap)
            (t1 / "dup-core.zim").symlink_to(core)

            mock_km = root / "mock-kiwix-manage"
            mock_km.write_text(
                "#!/usr/bin/env python3\n"
                "import sys, xml.etree.ElementTree as ET\n"
                "lib, cmd, zim = sys.argv[1], sys.argv[2], sys.argv[3]\n"
                "tree = ET.parse(lib)\n"
                "ET.SubElement(tree.getroot(), 'book', {'path': zim})\n"
                "tree.write(lib, encoding='utf-8', xml_declaration=True)\n",
                encoding="utf-8",
            )
            mock_km.chmod(0o755)

            env = os.environ.copy()
            env.update(
                {
                    "ORDNANCE_TIER0_DIR": str(t0),
                    "ORDNANCE_TIER1_DIR": str(t1),
                    "ORDNANCE_TIER2_DIR": str(root / "missing_tier2"),
                    "ORDNANCE_USB_DIR": str(root / "missing_usb"),
                    "ORDNANCE_RUN_DIR": str(run),
                    "ORDNANCE_LIBRARY_XML": str(run / "library.xml"),
                    "KIWIX_MANAGE_BIN": str(mock_km),
                }
            )
            res = subprocess.run(
                [str(REPO_ROOT / "packages/ordnance-knowledge/usr/local/bin/ordnance-kiwix-reindex"), "--no-signal"],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            xml_text = (run / "library.xml").read_text(encoding="utf-8")
            # Deduplication keeps the core ZIM listed once even when symlinked across tiers
            self.assertEqual(xml_text.count("<book "), 1)
            self.assertIn("ordnance-doctrine-core.zim", xml_text)


class TestRenderedKnowledgeSite(unittest.TestCase):
    def test_zero_external_urls_and_core_search_terms(self):
        html_core = REPO_ROOT / "knowledge" / "build" / "html_core"
        if not html_core.is_dir():
            subprocess.run(
                ["make", "-C", str(REPO_ROOT / "knowledge"), "render", "OFFLINE_CURATED_ONLY=1"],
                check=True,
            )
        leak_re = re.compile(r"https?://|//cdn\.|fonts\.googleapis", re.IGNORECASE)
        corpus_text = []
        for path in html_core.rglob("*"):
            if path.is_file() and path.suffix in {".html", ".css", ".js"}:
                content = path.read_text(encoding="utf-8")
                self.assertIsNone(leak_re.search(content), f"External URL leak detected in {path}")
                corpus_text.append(content)
        joined = "\n".join(corpus_text)
        for term in ("ICS 205", "AUXCOMM", "DSCA", "MGRS", "tourniquet"):
            self.assertIn(term.lower(), joined.lower(), f"Missing mandatory search term: {term}")

        # Verify redirects.tsv uses zimwriterfs 3-column TSV (url\ttitle\ttarget_url) with valid targets
        redirects_path = REPO_ROOT / "knowledge" / "build" / "redirects.tsv"
        self.assertTrue(redirects_path.is_file())
        lines = [ln for ln in redirects_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(lines), 10)
        for ln in lines:
            cols = ln.split("\t")
            self.assertEqual(len(cols), 3, f"Expected 3-column TSV row for zimwriterfs, got: {ln!r}")
            self.assertTrue((html_core / cols[2]).is_file(), f"Redirect target missing in html_core: {cols[2]}")


class TestBrandingAssetsAndDesktopEntry(unittest.TestCase):
    @staticmethod
    def _png_dimensions(path: Path) -> tuple[int, int, int]:
        import struct

        data = path.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Not a valid PNG: {path}"
        w, h, _bd, color_type = struct.unpack(">IIBB", data[16:26])
        return w, h, color_type

    def test_required_favicons_logos_and_hicolor_icons(self):
        fav48 = REPO_ROOT / "knowledge/static/icons/favicon-48.png"
        fav32 = REPO_ROOT / "knowledge/static/icons/favicon-32.png"
        apple = REPO_ROOT / "knowledge/static/icons/apple-touch-icon.png"
        self.assertEqual(self._png_dimensions(fav48), (48, 48, 6))
        self.assertEqual(self._png_dimensions(fav32), (32, 32, 6))
        self.assertEqual(self._png_dimensions(apple), (180, 180, 6))

        logo48 = REPO_ROOT / "knowledge/static/img/ordnance-knowledge-logo.png"
        logo96 = REPO_ROOT / "knowledge/static/img/ordnance-knowledge-logo@2x.png"
        self.assertEqual(self._png_dimensions(logo48)[1], 48)
        self.assertEqual(self._png_dimensions(logo96)[1], 96)

        pkg = REPO_ROOT / "packages/ordnance-knowledge"
        for sz in (16, 24, 32, 48, 64, 128, 256, 512):
            icon_p = pkg / f"usr/share/icons/hicolor/{sz}x{sz}/apps/ordnance-knowledge.png"
            self.assertTrue(icon_p.is_file(), f"Missing hicolor icon: {icon_p}")
            self.assertEqual(self._png_dimensions(icon_p), (sz, sz, 6))

        cc_logo = pkg / "usr/share/ordnance/static/ordnance-knowledge-logo.png"
        self.assertTrue(cc_logo.is_file())
        self.assertEqual(self._png_dimensions(cc_logo)[2], 6)

    def test_desktop_entry_spec_and_control_center_descriptor(self):
        import configparser
        import knowledge_panel

        desktop_path = REPO_ROOT / "packages/ordnance-knowledge/usr/share/applications/ordnance-knowledge.desktop"
        self.assertTrue(desktop_path.is_file())
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str
        cp.read(desktop_path, encoding="utf-8")
        self.assertIn("Desktop Entry", cp)
        entry = cp["Desktop Entry"]
        self.assertEqual(entry["Version"], "1.0")
        self.assertEqual(entry["Type"], "Application")
        self.assertEqual(entry["Name"], "Ordnance Knowledge")
        self.assertEqual(entry["Icon"], "ordnance-knowledge")
        self.assertEqual(entry["Categories"], "Utility;Education;Network;")
        self.assertIn("127.0.0.1:8088", entry["Exec"])

        tab = knowledge_panel.get_tab_descriptor()
        self.assertEqual(tab["icon_name"], "ordnance-knowledge")
        self.assertTrue(Path(tab["logo_path"]).is_file())

    def test_redlight_brand_filter_present_in_css(self):
        expected_filter = (
            "brightness(0) saturate(100%) invert(14%) sepia(95%) "
            "saturate(6500%) hue-rotate(358deg) brightness(80%) contrast(115%)"
        )
        for css_path in (
            REPO_ROOT / "knowledge/static/css/ordnance.css",
            REPO_ROOT / "packages/ordnance-knowledge/usr/share/ordnance/static/redlight.css",
        ):
            txt = css_path.read_text(encoding="utf-8")
            self.assertIn(".brand-logo", txt)
            self.assertIn(".brand-icon", txt)
            self.assertIn(expected_filter, txt)


class TestZimMetadataAndMirrorFetcher(unittest.TestCase):
    def test_manifest_openzim_metadata_limits_and_mirrors(self):
        import tomllib

        with (REPO_ROOT / "knowledge/manifest.toml").open("rb") as fh:
            manifest = tomllib.load(fh)
        meta = manifest["metadata"]
        self.assertLessEqual(len(meta["title"]), 30, meta["title"])
        self.assertLessEqual(len(meta["description"]), 80, meta["description"])
        self.assertGreaterEqual(len(meta["long_description"]), len(meta["description"]))
        self.assertLessEqual(len(meta["long_description"]), 4000)
        self.assertLessEqual(len(meta["pdfs_title"]), 30, meta["pdfs_title"])
        self.assertLessEqual(len(meta["pdfs_description"]), 80, meta["pdfs_description"])
        self.assertGreaterEqual(len(meta["pdfs_long_description"]), len(meta["pdfs_description"]))
        self.assertLessEqual(len(meta["pdfs_long_description"]), 4000)

        sources = manifest["sources"]
        self.assertEqual(len(sources), 19)
        for src in sources:
            self.assertIsInstance(src.get("urls"), list)
            self.assertGreaterEqual(len(src["urls"]), 2, f"Missing fallback mirrors for {src['id']}")

    def test_fetch_sources_browser_headers_and_mirror_fallback(self):
        import io
        import urllib.error

        sys.path.insert(0, str(REPO_ROOT / "knowledge/scripts"))
        import fetch_sources  # noqa: E402

        seen_headers = []

        class FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        def fake_opener(req, _timeout):
            seen_headers.append(dict(req.header_items()))
            if "404-mirror" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
            if "html-waf" in req.full_url:
                return FakeResp(b"\r\n\r\n<html><body>Blocked</body></html>")
            if "good-pdf" in req.full_url:
                return FakeResp(b"%PDF-1.7\n%mock-pdf-body\n%%EOF\n")
            raise AssertionError(f"Unexpected URL: {req.full_url}")

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "sample.pdf"
            win_url, errs = fetch_sources.fetch_with_mirrors(
                "test-doc",
                [
                    "https://armypubs.army.mil/404-mirror.pdf",
                    "https://armypubs.army.mil/html-waf.pdf",
                    "https://web.archive.org/good-pdf.pdf",
                ],
                dest,
                opener=fake_opener,
            )
            self.assertEqual(win_url, "https://web.archive.org/good-pdf.pdf")
            self.assertEqual(len(errs), 2)
            self.assertTrue(dest.read_bytes().startswith(b"%PDF-"))
            self.assertIn("Mozilla/5.0", seen_headers[0]["User-agent"])
            self.assertEqual(seen_headers[0]["Accept"], "application/pdf,application/octet-stream,*/*;q=0.8")
            self.assertEqual(seen_headers[0]["Referer"], "https://armypubs.army.mil/")

    def test_fetch_sources_retries_on_429_and_503(self):
        import io
        import urllib.error

        sys.path.insert(0, str(REPO_ROOT / "knowledge/scripts"))
        import fetch_sources  # noqa: E402

        attempts = []
        sleeps = []

        class FakeResp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        def flaky_opener(req, _timeout):
            attempts.append(req.full_url)
            if len(attempts) == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
            if len(attempts) == 2:
                raise urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)
            return FakeResp(b"%PDF-1.7\n%ok-after-retry\n%%EOF\n")

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "retry.pdf"
            fetch_sources.download_file(
                "https://training.fema.gov/retry.pdf",
                dest,
                opener=flaky_opener,
                max_retries=2,
                backoff_base=1.0,
                sleep_fn=sleeps.append,
            )
            self.assertEqual(len(attempts), 3)
            self.assertEqual(sleeps, [1.0, 2.0])
            self.assertTrue(dest.read_bytes().startswith(b"%PDF-"))

    def test_workflows_have_no_quoted_boolean_defaults_or_secrets_in_if(self):
        wf_dir = REPO_ROOT / ".github/workflows"
        for wf in sorted(wf_dir.glob("*.yml")):
            text = wf.read_text(encoding="utf-8")
            # Ensure no quoted boolean default values
            self.assertNotRegex(text, r"default:\s*['\"](?:true|false)['\"]", f"Quoted boolean default in {wf}")
            # Ensure zero secrets.* references inside any if: expression
            for line in text.splitlines():
                if re.match(r"^\s*if:\s*", line):
                    self.assertNotIn("secrets.", line, f"Disallowed secrets.* in if: expression in {wf}: {line}")

    def test_build_zim_rejects_oversized_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            (fake_bin / "zimwriterfs").write_text("#!/bin/sh\necho SHOULD_NOT_RUN\nexit 0\n", encoding="utf-8")
            (fake_bin / "zimwriterfs").chmod(0o755)
            src_dir = root / "html"
            src_dir.mkdir()
            bad_manifest = root / "bad.toml"
            bad_manifest.write_text(
                '[metadata]\nname = "x"\ntitle = "This Title Exceeds Thirty Characters Easily"\n'
                'description = "Short"\nversion = "1.0"\n',
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["PATH"] = f"{fake_bin}:{env['PATH']}"
            proc = subprocess.run(
                [
                    str(REPO_ROOT / "knowledge/scripts/build_zim.sh"),
                    "core",
                    str(src_dir),
                    str(root / "dist"),
                    str(bad_manifest),
                ],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("exceeds OpenZIM 30-char limit", proc.stderr)
            self.assertNotIn("SHOULD_NOT_RUN", proc.stdout)


if __name__ == "__main__":
    unittest.main()
