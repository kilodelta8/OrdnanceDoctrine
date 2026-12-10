#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: schema.py
# @description: Defines typed dataclasses and strict schema/security validation rules for Ordnancefile manifests, including [knowledge] and [knowledge.packs] sections.
# @andMore: License: GPL-3.0; Dependencies: Python 3.11+ (tomllib or tomli); Target: arm64/x86_64/macOS; Security: Enforces loopback-only Kiwix binding (127.0.0.1/::1), Tier-0 rootfs isolation, and OPSEC separation of /data/ordnance-local/.
#==========================================
"""@file schema.py
@brief Strict schema definition, TOML parser, and validator for Ordnancefile ([knowledge] & [knowledge.packs]).
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


VALID_ARCHES = {"arm64", "x86_64"}
VALID_PROFILES = {"field-node", "eoc-base", "handheld"}
VALID_EMCON = {"EMCON-NORMAL", "EMCON-SILENT"}
PACK_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,127}$")
HOSTNAME_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,252}$")


class OrdnancefileError(ValueError):
    """Raised when an Ordnancefile fails schema or security validation."""


@dataclass(frozen=True)
class NodeConfig:
    hostname: str = "ordnance-node"
    arch: str = "arm64"
    profile: str = "field-node"


@dataclass(frozen=True)
class NetworkConfig:
    lan_ip: str = "10.88.0.1"
    domain: str = "ordnance.local"


@dataclass(frozen=True)
class EmconConfig:
    default_mode: str = "EMCON-NORMAL"
    redlight_default: bool = False


@dataclass(frozen=True)
class KnowledgePacksConfig:
    tier1: list[str] = field(default_factory=list)
    tier2: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class KnowledgeConfig:
    enabled: bool = True
    serve_lan: bool = True
    dns_alias: str = "wiki.ordnance.local"
    bind_address: str = "127.0.0.1"
    bind_port: int = 8088
    tier0_core: str = "/usr/share/ordnance/zims/ordnance-doctrine-core.zim"
    nomad_coexistence: bool = True
    nomad_shared_dir: str = "/data/kiwix"
    opsec_local_dir: str = "/data/ordnance-local"
    packs: KnowledgePacksConfig = field(default_factory=KnowledgePacksConfig)


@dataclass(frozen=True)
class Ordnancefile:
    node: NodeConfig = field(default_factory=NodeConfig)
    network: NetworkConfig = field(default_factory=NetworkConfig)
    emcon: EmconConfig = field(default_factory=EmconConfig)
    knowledge: KnowledgeConfig = field(default_factory=KnowledgeConfig)


def _require_type(val, expected_type, field_name: str) -> None:
    if not isinstance(val, expected_type):
        raise OrdnancefileError(f"Field '{field_name}' must be {expected_type.__name__}, got {type(val).__name__}")


def _validate_pack_list(items: object, field_name: str) -> list[str]:
    if not isinstance(items, list):
        raise OrdnancefileError(f"Field '{field_name}' must be a list of pack names")
    out: list[str] = []
    seen: set[str] = set()
    for idx, item in enumerate(items):
        if not isinstance(item, str) or not PACK_NAME_RE.match(item):
            raise OrdnancefileError(
                f"Invalid pack identifier at {field_name}[{idx}]: {item!r} "
                f"(must match {PACK_NAME_RE.pattern})"
            )
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def validate_ordnancefile(raw: dict) -> Ordnancefile:
    if not isinstance(raw, dict):
        raise OrdnancefileError("Ordnancefile root must be a TOML table")

    node_raw = raw.get("node", {})
    _require_type(node_raw, dict, "node")
    hostname = node_raw.get("hostname", "ordnance-node")
    arch = node_raw.get("arch", "arm64")
    profile = node_raw.get("profile", "field-node")
    _require_type(hostname, str, "node.hostname")
    if not HOSTNAME_RE.match(hostname):
        raise OrdnancefileError(f"Invalid node.hostname: {hostname!r}")
    if arch not in VALID_ARCHES:
        raise OrdnancefileError(f"Invalid node.arch: {arch!r} (expected one of {sorted(VALID_ARCHES)})")
    if profile not in VALID_PROFILES:
        raise OrdnancefileError(f"Invalid node.profile: {profile!r} (expected one of {sorted(VALID_PROFILES)})")
    node_cfg = NodeConfig(hostname=hostname, arch=arch, profile=profile)

    net_raw = raw.get("network", {})
    _require_type(net_raw, dict, "network")
    lan_ip = net_raw.get("lan_ip", "10.88.0.1")
    domain = net_raw.get("domain", "ordnance.local")
    _require_type(lan_ip, str, "network.lan_ip")
    try:
        ipaddress.ip_address(lan_ip)
    except ValueError as exc:
        raise OrdnancefileError(f"Invalid network.lan_ip: {lan_ip!r}") from exc
    _require_type(domain, str, "network.domain")
    if not HOSTNAME_RE.match(domain):
        raise OrdnancefileError(f"Invalid network.domain: {domain!r}")
    net_cfg = NetworkConfig(lan_ip=lan_ip, domain=domain)

    emcon_raw = raw.get("emcon", {})
    _require_type(emcon_raw, dict, "emcon")
    default_mode = emcon_raw.get("default_mode", "EMCON-NORMAL")
    redlight_default = emcon_raw.get("redlight_default", False)
    if default_mode not in VALID_EMCON:
        raise OrdnancefileError(f"Invalid emcon.default_mode: {default_mode!r}")
    _require_type(redlight_default, bool, "emcon.redlight_default")
    emcon_cfg = EmconConfig(default_mode=default_mode, redlight_default=redlight_default)

    know_raw = raw.get("knowledge", {})
    _require_type(know_raw, dict, "knowledge")
    enabled = know_raw.get("enabled", True)
    serve_lan = know_raw.get("serve_lan", True)
    dns_alias = know_raw.get("dns_alias", "wiki.ordnance.local")
    bind_address = know_raw.get("bind_address", "127.0.0.1")
    bind_port = know_raw.get("bind_port", 8088)
    tier0_core = know_raw.get("tier0_core", "/usr/share/ordnance/zims/ordnance-doctrine-core.zim")
    nomad_coexistence = know_raw.get("nomad_coexistence", True)
    nomad_shared_dir = know_raw.get("nomad_shared_dir", "/data/kiwix")
    opsec_local_dir = know_raw.get("opsec_local_dir", "/data/ordnance-local")

    _require_type(enabled, bool, "knowledge.enabled")
    _require_type(serve_lan, bool, "knowledge.serve_lan")
    _require_type(dns_alias, str, "knowledge.dns_alias")
    _require_type(bind_address, str, "knowledge.bind_address")
    _require_type(bind_port, int, "knowledge.bind_port")
    _require_type(tier0_core, str, "knowledge.tier0_core")
    _require_type(nomad_coexistence, bool, "knowledge.nomad_coexistence")
    _require_type(nomad_shared_dir, str, "knowledge.nomad_shared_dir")
    _require_type(opsec_local_dir, str, "knowledge.opsec_local_dir")

    # Security hard constraint: kiwix-serve MUST bind strictly to loopback (never 0.0.0.0)
    if bind_address not in {"127.0.0.1", "::1"}:
        raise OrdnancefileError(
            f"Hard constraint violation: knowledge.bind_address must be loopback (127.0.0.1 or ::1), got {bind_address!r}"
        )
    if not (1024 <= bind_port <= 65535):
        raise OrdnancefileError(f"knowledge.bind_port must be in 1024..65535, got {bind_port}")
    if not HOSTNAME_RE.match(dns_alias):
        raise OrdnancefileError(f"Invalid knowledge.dns_alias: {dns_alias!r}")
    if not tier0_core.startswith("/usr/share/ordnance/zims/"):
        raise OrdnancefileError(
            f"Hard constraint violation: knowledge.tier0_core must live on read-only rootfs "
            f"(/usr/share/ordnance/zims/...), got {tier0_core!r}"
        )
    # OPSEC separation check: local encrypted operator data must never be inside /data/kiwix or /usr/share/ordnance/zims
    if opsec_local_dir.startswith("/data/kiwix") or opsec_local_dir.startswith("/usr/share/ordnance/zims"):
        raise OrdnancefileError(
            f"OPSEC violation: knowledge.opsec_local_dir ({opsec_local_dir!r}) must be separated from public ZIM storage"
        )

    packs_raw = know_raw.get("packs", {})
    _require_type(packs_raw, dict, "knowledge.packs")
    tier1 = _validate_pack_list(packs_raw.get("tier1", []), "knowledge.packs.tier1")
    tier2 = _validate_pack_list(packs_raw.get("tier2", []), "knowledge.packs.tier2")

    # Prevent duplicate pack entries across Tier 1 and Tier 2
    overlap = set(tier1) & set(tier2)
    if overlap:
        raise OrdnancefileError(f"Packs cannot appear in both tier1 and tier2: {sorted(overlap)}")

    packs_cfg = KnowledgePacksConfig(tier1=tier1, tier2=tier2)
    know_cfg = KnowledgeConfig(
        enabled=enabled,
        serve_lan=serve_lan,
        dns_alias=dns_alias,
        bind_address=bind_address,
        bind_port=bind_port,
        tier0_core=tier0_core,
        nomad_coexistence=nomad_coexistence,
        nomad_shared_dir=nomad_shared_dir,
        opsec_local_dir=opsec_local_dir,
        packs=packs_cfg,
    )
    return Ordnancefile(node=node_cfg, network=net_cfg, emcon=emcon_cfg, knowledge=know_cfg)


def load_ordnancefile(path: Path) -> Ordnancefile:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    return validate_ordnancefile(raw)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an OrdnanceOS Ordnancefile")
    parser.add_argument("path", type=Path, help="Path to Ordnancefile")
    parser.add_argument("--json", action="store_true", help="Print validated config as JSON")
    args = parser.parse_args()
    try:
        cfg = load_ordnancefile(args.path)
    except (OSError, tomllib.TOMLDecodeError, OrdnancefileError) as exc:
        print(f"[ordnancefile] INVALID: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(asdict(cfg), indent=2))
    else:
        print(
            f"[ordnancefile] VALID ({args.path}): host={cfg.node.hostname} arch={cfg.node.arch} "
            f"wiki={cfg.knowledge.dns_alias} tier1={len(cfg.knowledge.packs.tier1)} tier2={len(cfg.knowledge.packs.tier2)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
