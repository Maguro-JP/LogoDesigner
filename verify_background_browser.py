import io, json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image

html = Path(sys.argv[1]).read_text()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROME"), args=["--no-sandbox"])
    page = browser.new_page(accept_downloads=True)
    page.set_default_timeout(5000)
    page.route("http://logo.test/**", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.is_navigation_request() else r.abort())
    page.goto("http://logo.test/")
    bg = page.locator("#background")
    toggle = page.locator("#transparentBg")
    color = "#a24b70"
    toggle.uncheck()
    bg.fill(color)
    toggle.check()
    page.reload()
    def download(selector):
        with page.expect_download() as dl:
            page.click(selector)
        return Path(dl.value.path()).read_bytes()
    tests = {}
    tests["transparent"] = toggle.is_checked() and bg.is_disabled()
    svg = download("#saveSvg")
    tests["svg_transparent"] = b'fill="#a24b70"' not in svg
    png = Image.open(io.BytesIO(download("#exportPng"))).convert("RGBA")
    tests["png_transparent"] = png.getpixel((0, 0))[3] == 0
    spec = json.loads(download("#saveJson"))
    tests["portable_json"] = spec.get("background") == "transparent" and "background_color_input" not in spec
    toggle.uncheck()
    tests["last_color"] = bg.input_value() == color
    tests["svg_restored"] = b'fill="#a24b70"' in download("#saveSvg")
    tests["png_restored"] = Image.open(io.BytesIO(download("#exportPng"))).convert("RGBA").getpixel((0, 0)) == (162, 75, 112, 255)
    spec["background"] = "#153672"
    page.locator("#loadJson").set_input_files({"name":"logo.json","mimeType":"application/json","buffer":json.dumps(spec).encode()})
    page.wait_for_function("document.querySelector('#background').value === '#153672'")
    page.reload()
    tests["existing_import_and_opaque_reload"] = bg.input_value() == "#153672" and not toggle.is_checked()
    page.evaluate("""() => { for (const key of Object.keys(localStorage)) {
        const saved = JSON.parse(localStorage.getItem(key));
        saved.background = 'transparent';
        delete saved.background_color_input;
        localStorage.setItem(key, JSON.stringify(saved));
    } }""")
    page.reload()
    tests["legacy_transparent"] = toggle.is_checked() and bg.is_disabled()
    print(json.dumps(tests))
    sys.exit(not all(tests.values()))

