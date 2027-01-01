from __future__ import annotations

import unittest
from pathlib import Path

from backend.app.services import bank_pack, content_guard

BUNDLED = Path(__file__).resolve().parents[1] / "examples" / "bundled-banks" / "postgraduate-english-one.zip"


class ContentGuardTests(unittest.TestCase):
    def test_bundled_bank_passes_guard(self) -> None:
        package = bank_pack.load_bank_pack(BUNDLED)
        content_guard.validate_protected_units(package)

    def test_corrected_unit_with_old_content_is_rejected(self) -> None:
        package = bank_pack.load_bank_pack(BUNDLED)
        for paper in package["papers"]:
            for unit in paper["units"]:
                if content_guard.PROTECTED_UNIT_DIGESTS.get(str(unit.get("unitKey") or "")):
                    unit["instructions"] = str(unit.get("instructions") or "") + " legacy"
                    with self.assertRaisesRegex(ValueError, "已修正的旧内容"):
                        content_guard.validate_protected_units(package)
                    return
        self.fail("bundled package has no protected unit")


if __name__ == "__main__":
    unittest.main()
