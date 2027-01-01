"""Lightweight `.zip` question-bank package: manifest.json + bank.json + optional assets/.

Implementation is split across ``bank_pack_format`` (validation/loading),
``bank_pack_publish`` (preview/assets/publishing) and ``bank_pack_export``
(export). This module keeps the public import surface stable.
"""
from __future__ import annotations

from .bank_pack_export import export_package
from .bank_pack_format import (
    BankPackError,
    MAX_FILES,
    MAX_JSON_BYTES,
    MAX_PACKAGE_BYTES,
    MAX_TEXT_LENGTH,
    MAX_UNPACKED_BYTES,
    PACK_FORMAT,
    PACK_VERSION,
    flatten_blocks,
    load_bank_pack,
)
from .bank_pack_publish import build_preview, publish_package

__all__ = [
    "PACK_FORMAT",
    "PACK_VERSION",
    "MAX_PACKAGE_BYTES",
    "MAX_UNPACKED_BYTES",
    "MAX_FILES",
    "MAX_JSON_BYTES",
    "MAX_TEXT_LENGTH",
    "BankPackError",
    "flatten_blocks",
    "load_bank_pack",
    "build_preview",
    "publish_package",
    "export_package",
]
