"""Check SVG download decisions through the browser's actual click handler."""
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

CHROME = (os.environ.get("CHROME_BIN") or shutil.which("chromium")
          or shutil.which("google-chrome") or shutil.which("chrome"))
ROOT = Path(__file__).resolve().parent

BROWSER_DRIVER = r"""
(async () => {
  const actualSvg = '<svg xmlns="http://www.w3.org/2000/svg"><title>Logo</title></svg>';
  const outputs = [];
  let file;
  URL.createObjectURL = blob => { file = blob; return "blob:test-download"; };
  HTMLAnchorElement.prototype.click = function () {
    outputs.push([this.download, file]);
  };
  // Keep the response body completion deterministic under Chrome virtual time.
  // The DOMParser, button, status and Blob object are still real browser APIs.
  const response = (source, type) => ({
    ok: true, headers: new Headers({"Content-Type": type}),
    blob: async () => Object.assign(new Blob([source], {type}), {text: async () => source})
  });
  const cases = [
    ["html", () => response("<html><title>Service unavailable</title></html>", "text/html"), null, "SVG"],
    ["wrong-body", () => response("<html/>", "image/svg+xml"), null, "SVG"],
    ["truncated", () => response("<svg xmlns='http://www.w3.org/2000/svg'><g>", "image/svg+xml"), null, "SVG"],
    ["read-failed", () => ({ok: true, headers: new Headers({"Content-Type": "image/svg+xml"}), blob: async () => { throw new Error("Body not readable"); }}), null, "SVG"],
    ["valid", () => response(actualSvg, "image/svg+xml; charset=UTF-8"), "logo.svg", "サーバーから保存"],
    ["validation", () => ({ok: false, status: 400, json: async () => ({error: "brand is invalid"})}), null, "brand is invalid"],
    ["offline", () => { throw new TypeError("offline"); }, "logo.svg", "ブラウザ内"]
  ];
  const failures = [];
  document.getElementById("brand").value = "Test logo";
  for (const [name, getResponse, download, message] of cases) {
    outputs.length = 0;
    globalThis.fetch = async () => getResponse();
    const status = document.getElementById("status");
    status.textContent = "waiting";
    document.getElementById("saveSvg").click();
    for (let n = 0; n < 20 && status.textContent === "waiting"; n++) {
      await new Promise(resolve => setTimeout(resolve, 20));
    }
    const didSave = outputs.length === 1 && outputs[0][0] === download;
    if ((download ? !didSave : outputs.length !== 0)
         || !status.textContent.includes(message)
         || (!download && status.textContent.includes("保存しました"))
         || (name === "valid" && didSave && (await outputs[0][1].text()) !== actualSvg)) {
      failures.push(name + "=" + status.textContent + "(" + outputs.length + ")");
    }
  }
  document.body.dataset.svgCheck = failures.length ? failures.join(" | ") : "PASS";
})().catch(error => { document.body.dataset.svgCheck = String(error); });
"""


@unittest.skipUnless(CHROME, "Chromium がないため保存ボタンの試験を実行できません")
class BrowserSVGTest(unittest.TestCase):
    def test_svg_save_click_rejects_invalid_response_without_fallback(self):
        with tempfile.TemporaryDirectory() as path:
            folder = Path(path)
            page = folder / "index.html"
            source = (ROOT / "index.html").read_text(encoding="utf-8")
            page.write_text(source.replace("</body>", f"<script>{BROWSER_DRIVER}</script></body>"),
                            encoding="utf-8")
            proc = subprocess.run(
                [CHROME, "--headless", "--no-sandbox", "--no-first-run", "--disable-dev-shm-usage",
                 f"--user-data-dir={folder / 'chrome'}", "--virtual-time-budget=10000", "--dump-dom",
                 page.as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=35)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            value = re.search(r'<body[^>]*\bdata-svg-check="([^"]*)"', proc.stdout)
            self.assertIsNotNone(value, proc.stderr[-1500:])
            self.assertEqual(html.unescape(value[1]), "PASS")


if __name__ == "__main__":
    unittest.main()
