#!/usr/bin/env python3
'''
@file knowledge_panel.py
@author John S. Durham
@date 2026-12-10
@description GTK4/Libadwaita Knowledge & Doctrine panel for ordnance-control-center displaying the branded header logo, hicolor tab icon, Tier 0/1/2/USB ZIM inventory with SHA-256 verification, USB reindex button, and loopback quick-launch bar.
@andMore License: GPL-3.0. Dependencies: PyGObject (GTK 4.0) for GUI mode, Python 3.11+ stdlib for --json headless mode. Usage: knowledge_panel.py [--tab=knowledge] [--json].
'''

from __future__ import annotations

import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from knowledge_backend import KnowledgeInventoryService  # noqa: E402

TAB_ID = "knowledge"
TAB_TITLE = "Knowledge / Doctrine"
TAB_ICON_NAME = "ordnance-knowledge"


def resolve_brand_logo_path() -> Path | None:
    '''
    @brief Resolve the installed Control Center logo path, falling back to repo-local assets.
    @return Path to PNG logo or None if absent.
    '''
    repo_root = Path(__file__).resolve().parent.parent
    candidates = [
        Path(os.environ.get("ORDNANCE_BRAND_LOGO", "/usr/share/ordnance/static/ordnance-knowledge-logo.png")),
        repo_root / "packages" / "ordnance-knowledge" / "usr" / "share" / "ordnance" / "static" / "ordnance-knowledge-logo.png",
        repo_root / "knowledge" / "static" / "img" / "ordnance-knowledge-logo@2x.png",
        repo_root / "knowledge" / "static" / "img" / "ordnance-knowledge-logo.png",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def resolve_brand_icon_path() -> Path | None:
    '''
    @brief Resolve a fallback icon PNG path when running outside an installed hicolor icon theme.
    @return Path to 48x48 icon PNG or None if absent.
    '''
    repo_root = Path(__file__).resolve().parent.parent
    candidates = [
        Path("/usr/share/icons/hicolor/48x48/apps/ordnance-knowledge.png"),
        repo_root / "packages" / "ordnance-knowledge" / "usr" / "share" / "icons" / "hicolor" / "48x48" / "apps" / "ordnance-knowledge.png",
        repo_root / "knowledge" / "static" / "icons" / "favicon-48.png",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def get_tab_descriptor() -> dict:
    '''
    @brief Return tab metadata consumed by the ordnance-control-center sidebar registry.
    @return Dictionary containing id, title, icon_name, icon_fallback_path, and logo_path.
    '''
    logo = resolve_brand_logo_path()
    icon = resolve_brand_icon_path()
    return {
        "id": TAB_ID,
        "title": TAB_TITLE,
        "icon_name": TAB_ICON_NAME,
        "icon_fallback_path": str(icon) if icon else "",
        "logo_path": str(logo) if logo else "",
    }


def open_local_url(url: str) -> None:
    if not url.startswith("http://127.0.0.1:8088"):
        raise ValueError(f"Refusing non-loopback quick-launch URL: {url}")
    webbrowser.open(url)


def build_sidebar_tab_row():
    '''
    @brief Build the sidebar tab row using the ordnance-knowledge hicolor icon.
    @return Configured Gtk.Box widget.
    '''
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    icon_img = Gtk.Image.new_from_icon_name(TAB_ICON_NAME)
    icon_img.set_pixel_size(24)
    icon_img.add_css_class("brand-icon")
    lbl = Gtk.Label(label=TAB_TITLE)
    lbl.set_xalign(0.0)
    row_box.append(icon_img)
    row_box.append(lbl)
    return row_box


def build_gtk_panel(service: KnowledgeInventoryService):
    '''
    @brief Build the GTK4/Adwaita Knowledge & Doctrine view widget.
    @param service KnowledgeInventoryService instance backing inventory and actions.
    @return Root Gtk.Box widget for the panel.
    '''
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk

    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    root.set_margin_top(16)
    root.set_margin_bottom(16)
    root.set_margin_start(16)
    root.set_margin_end(16)

    # Header bar row with official Ordnance Knowledge logo
    header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    logo_path = resolve_brand_logo_path()
    if logo_path is not None:
        logo_pic = Gtk.Picture.new_for_filename(str(logo_path))
        logo_pic.set_size_request(140, 48)
        logo_pic.set_can_shrink(True)
        logo_pic.add_css_class("brand-logo")
        header_box.append(logo_pic)
    else:
        icon_img = Gtk.Image.new_from_icon_name(TAB_ICON_NAME)
        icon_img.set_pixel_size(40)
        icon_img.add_css_class("brand-icon")
        header_box.append(icon_img)

    title = Gtk.Label(label=TAB_TITLE)
    title.set_xalign(0.0)
    title.set_hexpand(True)
    title.add_css_class("title-2")
    header_box.append(title)

    status_label = Gtk.Label(label="Loopback Kiwix: http://127.0.0.1:8088")
    status_label.set_xalign(0.0)

    reindex_btn = Gtk.Button(label="Reindex & Mount USB ZIMs")
    reindex_btn.add_css_class("suggested-action")
    header_box.append(reindex_btn)

    verify_btn = Gtk.Button(label="Verify SHA-256")
    header_box.append(verify_btn)

    root.append(header_box)
    root.append(status_label)

    # Quick-Launch Bar (ICS Forms, AUXCOMM FOG, HF/CW/EAM Charts, WikiMed)
    ql_heading = Gtk.Label(label="Field Quick-Launch (http://127.0.0.1:8088)")
    ql_heading.set_xalign(0.0)
    ql_heading.add_css_class("heading")
    root.append(ql_heading)

    ql_box = Gtk.FlowBox()
    ql_box.set_selection_mode(Gtk.SelectionMode.NONE)
    ql_box.set_column_spacing(8)
    ql_box.set_row_spacing(8)
    root.append(ql_box)

    # Active ZIM Inventory List
    inv_heading = Gtk.Label(label="Active ZIM Inventory (Tier 0 / Tier 1 / Tier 2 / USB)")
    inv_heading.set_xalign(0.0)
    inv_heading.add_css_class("heading")
    root.append(inv_heading)

    inv_list = Gtk.ListBox()
    inv_list.set_selection_mode(Gtk.SelectionMode.NONE)
    inv_list.add_css_class("boxed-list")
    root.append(inv_list)

    def clear_children(container):
        child = container.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            container.remove(child)
            child = nxt

    def populate(compute_sha: bool = False):
        inv = service.list_inventory(compute_sha256=compute_sha)
        actions = service.quick_launch_actions(inv)

        clear_children(ql_box)
        for act in actions:
            btn = Gtk.Button(label=f"{act.label}\n{act.subtitle}")
            btn.set_tooltip_text(act.url)
            btn.connect("clicked", lambda _b, u=act.url: open_local_url(u))
            ql_box.append(btn)

        clear_children(inv_list)
        if not inv:
            empty_row = Gtk.Label(label="No ZIM archives detected. Verify Tier 0 /usr/share/ordnance/zims/.")
            empty_row.set_margin_top(10)
            empty_row.set_margin_bottom(10)
            inv_list.append(empty_row)
            return

        for item in inv:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row.set_margin_top(8)
            row.set_margin_bottom(8)
            row.set_margin_start(10)
            row.set_margin_end(10)

            badge = Gtk.Label(label=f"[{item.tier_badge}]")
            name_lbl = Gtk.Label(label=item.filename)
            name_lbl.set_hexpand(True)
            name_lbl.set_xalign(0.0)
            size_lbl = Gtk.Label(label=item.size_human)
            sha_lbl = Gtk.Label(label=f"SHA-256: {item.sha256_status}")

            row.append(badge)
            row.append(name_lbl)
            row.append(size_lbl)
            row.append(sha_lbl)
            inv_list.append(row)

    def on_reindex_clicked(_btn):
        reindex_btn.set_sensitive(False)
        status_label.set_text("Reindexing Tier 0 / Tier 1 / Tier 2 / USB ZIMs...")

        def worker():
            ok, msg = service.reindex_and_mount_usb()

            def done():
                reindex_btn.set_sensitive(True)
                status_label.set_text(("OK: " if ok else "ERROR: ") + msg.splitlines()[-1])
                populate(compute_sha=False)
                return False

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    def on_verify_clicked(_btn):
        status_label.set_text("Verifying SHA-256 digests across mounted ZIM tiers...")
        populate(compute_sha=True)
        status_label.set_text("SHA-256 verification complete.")

    reindex_btn.connect("clicked", on_reindex_clicked)
    verify_btn.connect("clicked", on_verify_clicked)

    populate(compute_sha=False)
    return root


def main() -> int:
    parser = argparse.ArgumentParser(description="OrdnanceOS Control Center — Knowledge / Doctrine View")
    parser.add_argument("--tab", default=TAB_ID, help="Target Control Center tab (default: knowledge)")
    parser.add_argument("--json", action="store_true", help="Output inventory, branding & quick-launch state as JSON")
    parser.add_argument("--verify-sha", action="store_true", help="Compute SHA-256 digests when outputting JSON")
    args = parser.parse_args()

    service = KnowledgeInventoryService()
    if args.json:
        import json

        payload = json.loads(service.snapshot_json(compute_sha256=args.verify_sha))
        payload["tab"] = get_tab_descriptor()
        print(json.dumps(payload, indent=2))
        return 0

    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    app = Gtk.Application(application_id="org.ordnanceos.ControlCenter.Knowledge")

    def on_activate(application):
        win = Gtk.ApplicationWindow(application=application, title="OrdnanceOS Control Center — Knowledge / Doctrine")
        win.set_icon_name(TAB_ICON_NAME)
        win.set_default_size(940, 640)
        win.set_child(build_gtk_panel(service))
        win.present()

    app.connect("activate", on_activate)
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
