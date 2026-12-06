"""版番号が VERSION・pyproject.toml・CHANGELOG で一致することの試験。"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class VersionConsistencyTest(unittest.TestCase):
    def test_version_files_agree(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), version)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        top = re.search(r"^## v(\d+\.\d+\.\d+)", changelog, re.MULTILINE)
        self.assertIsNotNone(top)
        self.assertEqual(top.group(1), version)


if __name__ == "__main__":
    unittest.main()
