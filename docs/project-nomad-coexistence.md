# Project NOMAD Coexistence Guide (Zero ZIM Duplication)

> **⚠️ UNDER DEVELOPMENT — USE / INSTALL AT YOUR OWN RISK**
> This software is actively under development. Features may be incomplete, unstable, or subject to breaking changes. Use, build, or install at your own risk.

> **🔄 CHECK BACK SOON AND OFTEN**
> Updates, fixes, and new features are regularly being pushed to new versions and Git release tags. Check back frequently for the latest releases.

> **🧪 LOOKING FOR TESTERS**
> We are actively looking for community testers to help break, verify, and improve the Ordnance Ecosystem. If you'd like to contribute test reports, explore the projects here:
> - **OrdnanceOS:** [https://kilodelta8.github.io/OrdnanceOS/](https://kilodelta8.github.io/OrdnanceOS/) (Source: [github.com/kilodelta8/OrdnanceOS](https://github.com/kilodelta8/OrdnanceOS))
> - **KiloCW:** [https://kilodelta8.github.io/KiloCW/](https://kilodelta8.github.io/KiloCW/) (Source: [github.com/kilodelta8/KiloCW](https://github.com/kilodelta8/KiloCW))

OrdnanceOS nodes frequently run **Project NOMAD** alongside native `ordnance-kiwix.service`. Because Tier-1 and Tier-2 ZIM archives (`wikipedia_en_all_maxi`, `wikimed_en_all_maxi`, `ifixit_en_all`, StackExchange) routinely exceed **100+ GB**, ZIM files MUST NEVER be duplicated between NOMAD and native `kiwix-serve`.

## Shared Directory Layout (`/data/kiwix`)

```text
/usr/share/ordnance/zims/          # Tier 0 (Read-Only RootFS p2) — ordnance-doctrine-core.zim
/data/kiwix/field/                 # Tier 1 (Persistent p3) — ordnance-doctrine-pdfs.zim, wikimed, ifixit, appropedia
/data/kiwix/base/                  # Tier 2 (Persistent p3) — wikipedia_en_all_maxi, wikivoyage, stackexchange, gutenberg
/media/ordnance-usb/zims/          # Removable USB hotplug ZIMs
/run/ordnance-kiwix/library.xml    # Atomic tmpfs Kiwix library (never written to flash/NVMe)
```

## Option A: Systemd Bind-Mount (Host NOMAD Installations)

Enable the shipped bind-mount unit so `/var/lib/nomad/kiwix` sees `/data/kiwix` read-only with zero extra disk usage:

```bash
sudo mkdir -p /var/lib/nomad/kiwix
sudo cp /usr/share/ordnance/nomad/data-kiwix-nomad.mount /etc/systemd/system/var-lib-nomad-kiwix.mount
sudo systemctl daemon-reload
sudo systemctl enable --now var-lib-nomad-kiwix.mount
```

## Option B: Docker Compose Override (Containerized Project NOMAD)

Launch Project NOMAD with the shipped Compose override so NOMAD mounts `/data/kiwix/field`, `/data/kiwix/base`, and Tier-0 `/usr/share/ordnance/zims` directly:

```bash
docker compose \
  -f /opt/nomad/docker-compose.yml \
  -f /usr/share/ordnance/nomad/docker-compose.nomad-override.yml \
  up -d
```

## Deduplication & EMCON Guarantees

1. `ordnance-kiwix-reindex` canonicalizes every discovered `.zim` path (`realpath`) before calling `kiwix-manage`, so bind-mounts or symlinks pointing back to `/data/kiwix/` never produce duplicate entries in `/run/ordnance-kiwix/library.xml`.
2. Both native `kiwix-serve` (`127.0.0.1:8088`) and NOMAD's container (`127.0.0.1:8089`) bind strictly to loopback; all LAN traffic passes through Nginx (`10.88.0.1:80`, `wiki.ordnance.local`), keeping `EMCON-SILENT` and `Red-Light Night Vision` enforced across both services.
3. Operator-specific data (`operator.toml`, filled ICS-205/213 forms, repeater lists) NEVER lives in `/data/kiwix/` — keep it strictly inside LUKS2-encrypted `/data/ordnance-local/`.
