"""継続バグ探索（Issue #4）で報告された不具合の回帰テスト。

各テストは、対応する不具合が直る前は失敗し、直った後に合格する。
"""

import re
import unittest

from logo_core import DEFAULTS, _num, build_svg, initials, validate_spec


class TestNumRoundingMatchesJs(unittest.TestCase):
    """_num の丸めが JS 版 num（Math.round、0.5 切り上げ）と一致すること。"""

    def test_half_up(self):
        self.assertEqual(_num(0.125), "0.13")
        self.assertEqual(_num(5.805), "5.81")

    def test_plain_values_unchanged(self):
        self.assertEqual(_num(512), "512")
        self.assertEqual(_num(2.5), "2.5")
        self.assertEqual(_num(0.1), "0.1")


class TestCamelCaseInitials(unittest.TestCase):
    """同梱版だけにあったキャメルケース処理（AtelIer → AI）が本体にもあること。"""

    def test_camel_case(self):
        self.assertEqual(initials("AtelIer"), "AI")

    def test_all_caps_unchanged(self):
        self.assertEqual(initials("IBM"), "IB")
        self.assertEqual(initials("Maguro"), "MA")


class TestBadgeGeometricInnerCircle(unittest.TestCase):
    """badge × geometric で内円が外円と同色になって消えないこと。"""

    def test_inner_circle_uses_primary(self):
        svg = build_svg({"brand": "Maguro", "shape": "badge", "style": "geometric",
                         "primary": "#2563eb", "accent": "#f59e0b"})
        inner = re.findall(r'<circle[^>]*fill="none"[^>]*/>', svg)
        self.assertEqual(len(inner), 1)
        self.assertIn('stroke="#2563eb"', inner[0])
        self.assertNotIn('stroke="#f59e0b"', inner[0])

    def test_inner_circle_keeps_accent_for_other_styles(self):
        svg = build_svg({"brand": "Maguro", "shape": "badge", "style": "monogram",
                         "primary": "#2563eb", "accent": "#f59e0b"})
        inner = re.findall(r'<circle[^>]*fill="none"[^>]*/>', svg)
        self.assertEqual(len(inner), 1)
        self.assertIn('stroke="#f59e0b"', inner[0])


class TestDefaultsSingleSource(unittest.TestCase):
    """validate_spec の既定値が DEFAULTS と一致すること（DEFAULTS が単一の源）。"""

    def test_defaults_match(self):
        spec = validate_spec({"brand": "Maguro"})
        for key in ("format", "tagline", "shape", "style", "primary", "accent",
                    "text_color", "background", "layout", "size"):
            self.assertEqual(spec[key], DEFAULTS[key], key)


if __name__ == "__main__":
    unittest.main()
