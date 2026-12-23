"""Exercise actual Qt preview and file PNG, not only generated SVG markup."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
try:
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication, QFileDialog, QPushButton
    from atelier_extension.logo_designer.extension import LogoDialog
    HAS_QT=True
except ImportError:
    HAS_QT=False


def span(image):
    return [x for x in range(image.width()) if any(image.pixelColor(x,y).alpha() for y in range(image.height()))]


@unittest.skipUnless(HAS_QT,"Qt required")
class LogoTextWidth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_long_logo_preview_and_png_show_the_whole_text(self):
        dlg=LogoDialog()
        try:
            dlg.layout.setCurrentIndex(dlg.layout.findData("text-only"))
            dlg.background.setText("transparent")
            dlg.brand.setText("W"*30)
            preview=dlg.preview.pixmap().toImage()
            px=span(preview)
            self.assertTrue(px)
            self.assertGreaterEqual(min(px),7)
            self.assertLess(max(px),preview.width()-7)
            self.assertIn("textLength=",dlg.current_svg())
            with TemporaryDirectory() as tmp:
                out=Path(tmp)/"long.png"
                btn=next(b for b in dlg.findChildren(QPushButton) if b.text().startswith("PNGで保存"))
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"PNG")):
                    btn.click()
                image=QImage(str(out))
                px=span(image)
                self.assertEqual((image.width(),image.height()),(512,512))
                self.assertGreaterEqual(min(px),7)
                self.assertLess(max(px),image.width()-7)
        finally:
            dlg.close()

    def test_short_name_matches_native_qt_svg(self):
        dlg=LogoDialog()
        try:
            dlg.brand.setText("Maguro")
            preview=dlg.preview.pixmap().toImage()
            same=QImage(preview.size(),preview.format())
            same.fill(0)
            draw=QPainter(same)
            QSvgRenderer(dlg.current_svg().encode("utf-8")).render(draw)
            draw.end()
            self.assertEqual(preview.constBits().tobytes(),same.constBits().tobytes())
        finally:
            dlg.close()
