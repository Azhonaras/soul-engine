"""Regression tests: first install."""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import install


class FirstInstallTests(unittest.TestCase):
    def test_admin_key_created_when_soul_dir_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            soul_dir = Path(tmp) / "nested" / ".soul"
            with contextlib.redirect_stdout(io.StringIO()):
                key_path = install.init_admin_key(soul_dir)
                first = key_path.read_text(encoding="utf-8")
                install.init_admin_key(soul_dir)
            self.assertEqual(len(first.strip()), 64)
            self.assertEqual(key_path.read_text(encoding="utf-8"), first, "re-run must keep the key")


if __name__ == "__main__":
    unittest.main()
