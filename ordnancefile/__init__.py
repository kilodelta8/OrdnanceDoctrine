#==========================================
# @author: John S. Durham
# @date: 12/09/2026
# @file: __init__.py
# @description: Public package exports for the Ordnancefile TOML parser and strict security/schema validator.
# @andMore: License: GPL-3.0; Dependencies: Python 3.11+ stdlib; Target: arm64/x86_64/macOS; Exposes dataclasses and load/validate entrypoints for OrdnanceOS tooling.
#==========================================
"""@file __init__.py
@brief Ordnancefile parser and strict schema validator exports for OrdnanceOS nodes.
"""

from .schema import (
    EmconConfig,
    KnowledgeConfig,
    KnowledgePacksConfig,
    NetworkConfig,
    NodeConfig,
    Ordnancefile,
    OrdnancefileError,
    load_ordnancefile,
    validate_ordnancefile,
)

__all__ = [
    "EmconConfig",
    "KnowledgeConfig",
    "KnowledgePacksConfig",
    "NetworkConfig",
    "NodeConfig",
    "Ordnancefile",
    "OrdnancefileError",
    "load_ordnancefile",
    "validate_ordnancefile",
]
