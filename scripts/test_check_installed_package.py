"""scripts/check_installed_package.py refuses a polyester that is not an install.

CI's test environment installs the checkout in editable mode, so the package it
imports is this checkout's source: the check must refuse it rather than pass
for a published install it never saw.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_installed_package  # noqa: E402


class CheckInstalledPackageTest(unittest.TestCase):
    def test_the_checkout_does_not_pass_for_an_install(self) -> None:
        try:
            import polyester
        except ImportError:
            self.skipTest("polyester is not importable here")
        if not Path(polyester.__file__).resolve().is_relative_to(check_installed_package.CHECKOUT):
            self.skipTest("polyester is installed, not this checkout")
        with self.assertRaises(SystemExit) as refused:
            check_installed_package.check(None)
        self.assertIn("imported from the checkout", str(refused.exception))


if __name__ == "__main__":
    unittest.main()
