"""index.html の JS 実装が Python 版（logo_core）と同じ検証・生成をすること。

node が無い環境では skip する。JS は <script> のうち DOM を触る前までを
切り出して評価し、純粋関数（validateSpec / buildSvg / initials）だけを確かめる。
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")

DRIVER = r"""
const cases = [
  // [spec, 期待: "ok" か検証エラーの断片]
  [{brand: "Maguro"}, "ok"],
  [{brand: ""}, "brand"],
  [{brand: "x".repeat(31)}, "brand"],
  [{brand: "Maguro"}, "brand"],
  [{brand: "Maguro", tagline: "x".repeat(61)}, "tagline"],
  [{brand: "Maguro", shape: "star"}, "shape"],
  [{brand: "Maguro", style: "fancy"}, "style"],
  [{brand: "Maguro", layout: "diagonal"}, "layout"],
  [{brand: "Maguro", primary: "red"}, "primary"],
  [{brand: "Maguro", background: "transparent"}, "ok"],
  [{brand: "Maguro", size: 127}, "size"],
  [{brand: "Maguro", size: 512.5}, "size"]
];
let failures = 0;
for (const [spec, want] of cases) {
  const full = Object.assign({}, DEFAULTS, spec);
  const err = validateSpec(full);
  const ok = want === "ok" ? err === null : (err !== null && err.includes(want));
  if (!ok) { failures++; console.log("FAIL validate", JSON.stringify(spec), "->", err); }
  if (want === "ok") {
    try { buildSvg(full); } catch (e) { failures++; console.log("FAIL build", e.message); }
  } else {
    try { buildSvg(full); failures++; console.log("FAIL build should throw", JSON.stringify(spec)); }
    catch (e) { /* 検証で弾かれるのが正しい */ }
  }
}
if (initials("AtelIer") !== "AI") { failures++; console.log("FAIL initials AtelIer ->", initials("AtelIer")); }
if (initials("Maguro") !== "MA") { failures++; console.log("FAIL initials Maguro"); }
const badgeSvg = buildSvg(Object.assign({}, DEFAULTS, {brand: "Maguro", shape: "badge", style: "geometric"}));
const inner = badgeSvg.match(/<circle[^>]*fill="none"[^>]*\/>/);
if (!inner || !inner[0].includes('stroke="' + DEFAULTS.primary + '"')) {
  failures++; console.log("FAIL badge inner", inner && inner[0]);
}
// Python 版と同じ代表ケースで SVG が一致すること
const ref = {format: FORMAT, brand: "Maguro", tagline: "つくる、たのしむ。", shape: "hexagon",
  style: "geometric", primary: "#2563eb", accent: "#f59e0b", text_color: "#111827",
  background: "#ffffff", layout: "icon-left", size: 512};
console.log("SVG:" + buildSvg(ref));
// サーバーの 400 は「接続できない」と取り違えず、server-error として返すこと
(async () => {
  const good = Object.assign({}, DEFAULTS, {brand: "Maguro"});
  globalThis.fetch = async () => ({ ok: false, status: 400,
    json: async () => ({ error: "brand は 30 文字以内である必要があります" }) });
  const r400 = await fetchServerSvg(good);
  if (r400.kind !== "server-error" || !r400.message.includes("brand")) {
    failures++; console.log("FAIL fetch 400 ->", JSON.stringify(r400));
  }
  globalThis.fetch = async () => { throw new TypeError("fetch failed"); };
  const rDown = await fetchServerSvg(good);
  if (rDown.kind !== "unreachable") { failures++; console.log("FAIL fetch down ->", JSON.stringify(rDown)); }
  globalThis.fetch = async () => new Response("<html/>", {headers: {"Content-Type": "text/html"}});
  const wrongType = await fetchServerSvg(good);
  if (wrongType.kind !== "server-error") { failures++; console.log("FAIL fetch HTTP 200 non-SVG"); }
  globalThis.fetch = async () => ({
    ok: true, headers: new Headers({"Content-Type": "image/svg+xml"}),
    blob: async () => { throw new Error("body read failed"); }
  });
  const readFailed = await fetchServerSvg(good);
  if (readFailed.kind !== "server-error") { failures++; console.log("FAIL fetch body read"); }
  // Real XML parsing and the download button are verified in test_browser_svg.py.
  console.log(failures === 0 ? "ALL OK" : ("FAILURES " + failures));
})();
"""


@unittest.skipUnless(NODE, "node が無い環境では JS の試験をしない")
class TestIndexHtmlJs(unittest.TestCase):
    def _run_js(self) -> str:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        script = html.split("<script>", 1)[1].split("</script>", 1)[0]
        pure = script.split("const $ =", 1)[0]
        proc = subprocess.run([NODE, "-e", pure + DRIVER],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_js_validation_and_generation(self):
        out = self._run_js()
        self.assertIn("ALL OK", out, out)

    def test_js_svg_matches_python(self):
        out = self._run_js()
        js_svg = next(line[4:] for line in out.splitlines() if line.startswith("SVG:"))
        from logo_core import build_svg
        py_svg = build_svg({"brand": "Maguro", "tagline": "つくる、たのしむ。",
                            "shape": "hexagon", "style": "geometric",
                            "layout": "icon-left", "size": 512})
        self.assertEqual(js_svg, py_svg)


if __name__ == "__main__":
    unittest.main()
